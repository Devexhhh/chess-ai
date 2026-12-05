from pathlib import Path

import chess
import chess.engine
import chess.pgn


class TacticalAnalyzer:
    def __init__(
        self,
        engine_path,
        depth=15,
        time_limit=0.5,
        multipv=3,
        significant_loss_cp=80,
    ):
        self.engine_path = str(Path(engine_path).resolve())
        self.depth = depth
        self.time_limit = time_limit
        self.multipv = multipv
        self.significant_loss_cp = significant_loss_cp

        if not Path(self.engine_path).exists():
            raise FileNotFoundError(
                f"Stockfish executable not found: {self.engine_path}"
            )

    def get_analysis_limit(self):
        if self.depth is not None:
            return chess.engine.Limit(depth=self.depth)

        return chess.engine.Limit(time=self.time_limit)

    @staticmethod
    def configure_engine(engine):
        settings = {}

        if "Skill Level" in engine.options:
            settings["Skill Level"] = 20

        if "UCI_LimitStrength" in engine.options:
            settings["UCI_LimitStrength"] = False

        if settings:
            engine.configure(settings)

    @staticmethod
    def convert_pv_to_san(board, pv, max_moves=8):
        """
        Convert a UCI principal variation into readable SAN notation.
        """

        temp_board = board.copy()
        san_moves = []

        for move in pv[:max_moves]:
            if not temp_board.is_legal(move):
                break

            san_moves.append(temp_board.san(move))
            temp_board.push(move)

        return " ".join(san_moves)

    @staticmethod
    def get_move_features(board, move):
        """
        Identify basic forcing characteristics of a move.

        These are move properties, not proof of a tactical combination.
        """

        features = []

        if board.is_capture(move):
            features.append("Capture")

        if board.gives_check(move):
            features.append("Check")

        if move.promotion:
            features.append(f"Promotion to {chess.piece_name(move.promotion).title()}")

        if not features:
            features.append("Quiet move")

        return features

    @staticmethod
    def detect_fork(board, move):
        """
        Detect whether the piece making a move attacks
        at least two valuable enemy pieces afterward.

        This identifies a fork pattern, not necessarily
        a tactically winning fork.
        """

        mover = board.turn
        gives_check = board.gives_check(move)

        # Work on a copy so the original game position is unchanged.
        position = board.copy()
        position.push(move)

        attacker = position.piece_at(move.to_square)

        if attacker is None:
            return None

        # Find every square attacked by the moved piece.
        attacked_squares = position.attacks(move.to_square)

        targets = []

        # Pawns are excluded to avoid reporting ordinary pawn attacks
        # as valuable-piece forks.
        valuable_types = {
            chess.KNIGHT,
            chess.BISHOP,
            chess.ROOK,
            chess.QUEEN,
            chess.KING,
        }

        for square in attacked_squares:
            target = position.piece_at(square)

            if target is None:
                continue

            if target.color == mover:
                continue

            if target.piece_type not in valuable_types:
                continue

            targets.append(
                {
                    "square": chess.square_name(square),
                    "piece": chess.piece_name(target.piece_type).title(),
                    "symbol": target.symbol(),
                    "is_king": target.piece_type == chess.KING,
                }
            )

        # A fork must attack at least two enemy targets,
        # including at least one non-king target.
        if len(targets) < 2:
            return None

        non_king_targets = [target for target in targets if not target["is_king"]]

        if not non_king_targets:
            return None

        return {
            "attacker": chess.piece_name(attacker.piece_type).title(),
            "attacker_square": chess.square_name(move.to_square),
            "targets": targets,
            "target_count": len(targets),
            "gives_check": gives_check,
            "fork_type": ("Check fork" if gives_check else "Direct fork"),
        }

    @staticmethod
    def get_pins_for_position(board, attacker_color):
        """
        Find all absolute and relative pins created by
        sliders belonging to attacker_color.

        Returns a dictionary keyed by attacker, pinned piece,
        target piece, and pin type.
        """

        pins = {}

        directions = {
            chess.ROOK: [(0, 1), (0, -1), (1, 0), (-1, 0)],
            chess.BISHOP: [(1, 1), (1, -1), (-1, 1), (-1, -1)],
            chess.QUEEN: [
                (0, 1),
                (0, -1),
                (1, 0),
                (-1, 0),
                (1, 1),
                (1, -1),
                (-1, 1),
                (-1, -1),
            ],
        }

        piece_values = {
            chess.PAWN: 1,
            chess.KNIGHT: 3,
            chess.BISHOP: 3,
            chess.ROOK: 5,
            chess.QUEEN: 9,
            chess.KING: 100,
        }

        for attacker_square, attacker_piece in board.piece_map().items():

            if attacker_piece.color != attacker_color:
                continue

            if attacker_piece.piece_type not in directions:
                continue

            for df, dr in directions[attacker_piece.piece_type]:

                file = chess.square_file(attacker_square) + df
                rank = chess.square_rank(attacker_square) + dr

                encountered = []

                while 0 <= file < 8 and 0 <= rank < 8:
                    square = chess.square(file, rank)
                    piece = board.piece_at(square)

                    if piece is not None:
                        encountered.append((square, piece))

                        # We only need the first two occupied squares.
                        if len(encountered) == 2:
                            break

                    file += df
                    rank += dr

                if len(encountered) != 2:
                    continue

                pinned_square, pinned_piece = encountered[0]
                target_square, target_piece = encountered[1]

                # Both pieces must belong to the opponent.
                if pinned_piece.color == attacker_color:
                    continue

                if target_piece.color == attacker_color:
                    continue

                # Determine whether the line creates a pin.
                if target_piece.piece_type == chess.KING:
                    pin_type = "Absolute pin"

                elif (
                    piece_values[target_piece.piece_type]
                    > piece_values[pinned_piece.piece_type]
                ):
                    pin_type = "Relative pin"

                else:
                    continue

                pin_key = (
                    attacker_square,
                    pinned_square,
                    target_square,
                    pin_type,
                )

                pins[pin_key] = {
                    "attacker": chess.piece_name(attacker_piece.piece_type).title(),
                    "attacker_square": chess.square_name(attacker_square),
                    "pinned_piece": chess.piece_name(pinned_piece.piece_type).title(),
                    "pinned_square": chess.square_name(pinned_square),
                    "target_piece": chess.piece_name(target_piece.piece_type).title(),
                    "target_square": chess.square_name(target_square),
                    "pin_type": pin_type,
                }

        return pins

    @staticmethod
    def detect_pin(board, move):
        """
        Detect new pins created by a move.

        Checks the position before and after the move,
        returning only newly created pin patterns.
        """

        attacker_color = board.turn

        # Find pins that already existed.
        previous_pins = TacticalAnalyzer.get_pins_for_position(board, attacker_color)

        # Play the move on a copy of the board.
        position = board.copy()
        position.push(move)

        # Find pins after the move.
        current_pins = TacticalAnalyzer.get_pins_for_position(position, attacker_color)

        # Keep only pins that were not present before.
        new_pin_keys = current_pins.keys() - previous_pins.keys()

        return [current_pins[key] for key in new_pin_keys]

    @staticmethod
    def compare_scores(best_score, played_score):
        """
        Compare evaluations from the moving player's perspective.

        Returns centipawn loss when both scores are ordinary evaluations.
        Mate situations are handled separately.
        """

        best_is_mate = best_score.is_mate()
        played_is_mate = played_score.is_mate()

        # The best move preserves a forced win by checkmate,
        # but the played move does not.
        if best_is_mate and best_score.mate() > 0:
            if not played_is_mate or played_score.mate() < 0:
                return {
                    "loss_cp": None,
                    "mate_event": "Missed forced mate",
                }

        # The played move allows the opponent to force checkmate.
        if played_is_mate and played_score.mate() < 0:
            if not best_is_mate or best_score.mate() >= 0:
                return {
                    "loss_cp": None,
                    "mate_event": "Allowed forced mate",
                }

        # Both evaluations are ordinary centipawn scores.
        if not best_is_mate and not played_is_mate:
            loss_cp = max(
                0,
                best_score.score() - played_score.score(),
            )

            return {
                "loss_cp": loss_cp,
                "mate_event": None,
            }

        # Both evaluations indicate mate.
        if best_is_mate and played_is_mate:
            best_mate = best_score.mate()
            played_mate = played_score.mate()

            if best_mate * played_mate < 0:
                return {
                    "loss_cp": None,
                    "mate_event": "Forced-mate outcome changed",
                }

            return {
                "loss_cp": None,
                "mate_event": "Both lines contain a forced mate",
            }

        return {
            "loss_cp": None,
            "mate_event": "Inconclusive mate comparison",
        }

    def inspect_played_line(self, board, played_pv):
        """
        Inspect the opponent's first engine-recommended reply
        after the move that was actually played.
        """

        if len(played_pv) < 2:
            return {
                "reply": None,
                "reply_features": [],
            }

        temp_board = board.copy()
        played_move = played_pv[0]

        if not temp_board.is_legal(played_move):
            return {
                "reply": None,
                "reply_features": [],
            }

        temp_board.push(played_move)

        opponent_reply = played_pv[1]

        if not temp_board.is_legal(opponent_reply):
            return {
                "reply": None,
                "reply_features": [],
            }

        return {
            "reply": temp_board.san(opponent_reply),
            "reply_features": self.get_move_features(
                temp_board,
                opponent_reply,
            ),
        }

    def analyze_pgn(self, pgn_path):
        pgn_path = Path(pgn_path)

        if not pgn_path.exists():
            raise FileNotFoundError(f"PGN file not found: {pgn_path}")

        with pgn_path.open("r", encoding="utf-8") as pgn_file:
            game = chess.pgn.read_game(pgn_file)

        if game is None:
            raise ValueError(f"No valid chess game found in: {pgn_path}")

        board = game.board()
        tactical_analyses = []

        engine = chess.engine.SimpleEngine.popen_uci(self.engine_path)

        try:
            self.configure_engine(engine)

            print("\nStarting tactical analysis...")
            print(f"PGN: {pgn_path.name}")
            print(f"Analysis depth: {self.depth}")
            print(f"Candidate lines: {self.multipv}")
            print(f"Significant-loss threshold: " f"{self.significant_loss_cp} cp\n")

            for ply, move in enumerate(
                game.mainline_moves(),
                start=1,
            ):
                if not board.is_legal(move):
                    raise ValueError(f"Illegal move at ply {ply}: {move}")

                mover = board.turn
                player = "White" if mover == chess.WHITE else "Black"

                played_move_san = board.san(move)

                # 1. Get Stockfish's strongest candidate lines.
                candidate_lines = engine.analyse(
                    board,
                    self.get_analysis_limit(),
                    multipv=self.multipv,
                )

                if isinstance(candidate_lines, dict):
                    candidate_lines = [candidate_lines]

                if not candidate_lines:
                    raise RuntimeError(f"Stockfish returned no analysis at ply {ply}.")

                best_info = candidate_lines[0]
                best_move = best_info["pv"][0]
                best_move_san = board.san(best_move)

                # 2. Analyze the actual move from the same position.
                played_info = engine.analyse(
                    board,
                    self.get_analysis_limit(),
                    root_moves=[move],
                )

                best_score = best_info["score"].pov(mover)
                played_score = played_info["score"].pov(mover)

                comparison = self.compare_scores(
                    best_score,
                    played_score,
                )
                if move == best_move:
                    comparison["loss_cp"] = 0

                loss_cp = comparison["loss_cp"]
                mate_event = comparison["mate_event"]

                # 3. Inspect the forcing characteristics of both moves.
                best_features = self.get_move_features(
                    board,
                    best_move,
                )

                played_features = self.get_move_features(
                    board,
                    move,
                )

                best_is_forcing = any(
                    feature in best_features for feature in ["Capture", "Check"]
                ) or any(feature.startswith("Promotion") for feature in best_features)

                played_is_best = move == best_move

                # 4. Inspect the opponent's likely response to the
                # move that was actually played.
                played_pv = played_info.get("pv", [])

                opponent_response = self.inspect_played_line(
                    board,
                    played_pv,
                )

                reply_features = opponent_response["reply_features"]

                opponent_reply_is_forcing = any(
                    feature in reply_features for feature in ["Capture", "Check"]
                ) or any(feature.startswith("Promotion") for feature in reply_features)

                # 5. Detect a fork created by the actual move.

                fork = self.detect_fork(board, move)
                pins = self.detect_pin(board, move)

                findings = []

                if fork:
                    findings.append("Fork candidate")

                    if fork["gives_check"]:
                        findings.append("Check fork candidate")

                for pin in pins:
                    findings.append(f"{pin['pin_type']} candidate")

                if mate_event == "Missed forced mate":
                    findings.append("Missed forced mate")

                elif mate_event == "Allowed forced mate":
                    findings.append("Allowed forced mate")

                elif mate_event == "Forced-mate outcome changed":
                    findings.append("Changed forced-mate outcome")

                if (
                    not played_is_best
                    and best_is_forcing
                    and loss_cp is not None
                    and loss_cp >= self.significant_loss_cp
                ):
                    findings.append("Missed forcing opportunity")

                if (
                    not played_is_best
                    and opponent_reply_is_forcing
                    and loss_cp is not None
                    and loss_cp >= self.significant_loss_cp
                ):
                    findings.append("Allowed forcing response")

                if played_is_best and best_is_forcing:
                    findings.append("Played engine-recommended forcing move")

                if not findings:
                    findings.append("No significant tactical event detected")

                # 6. Save the move's tactical analysis.
                analysis = {
                    "ply": ply,
                    "fork": fork,
                    "fork_detected": fork is not None,
                    "pins": pins,
                    "pin_detected": bool(pins),
                    "move_number": board.fullmove_number,
                    "player": player,
                    "played_move": played_move_san,
                    "best_move": best_move_san,
                    "played_is_best": played_is_best,
                    "loss_cp": loss_cp,
                    "mate_event": mate_event,
                    "best_features": best_features,
                    "played_features": played_features,
                    "opponent_reply": opponent_response["reply"],
                    "opponent_reply_features": reply_features,
                    "best_line": self.convert_pv_to_san(
                        board,
                        best_info.get("pv", []),
                    ),
                    "played_line": self.convert_pv_to_san(
                        board,
                        played_pv,
                    ),
                    "findings": findings,
                }

                tactical_analyses.append(analysis)

                # Print only significant findings to keep the
                # terminal output readable.
                significant_findings = [
                    finding
                    for finding in findings
                    if finding != "No significant tactical event detected"
                    and finding != "Played engine-recommended forcing move"
                ]

                if significant_findings:
                    loss_display = f"{loss_cp} cp" if loss_cp is not None else "Mate/NA"

                    print(
                        f"{board.fullmove_number:>3}. {player:<5} | "
                        f"{played_move_san:<7} | "
                        f"Best: {best_move_san:<7} | "
                        f"Loss: {loss_display:<9} | "
                        f"{', '.join(significant_findings)}"
                    )

                board.push(move)

        finally:
            engine.quit()

        return game, tactical_analyses

    def generate_report(
        self,
        game,
        tactical_analyses,
        pgn_path,
    ):
        report_lines = []

        report_lines.append("=" * 80)
        report_lines.append("CHESS TACTICAL ANALYSIS REPORT")
        report_lines.append("=" * 80)

        report_lines.append(f"Event: {game.headers.get('Event', 'Unknown')}")
        report_lines.append(f"Date: {game.headers.get('Date', 'Unknown')}")
        report_lines.append(f"White: {game.headers.get('White', 'Unknown')}")
        report_lines.append(f"Black: {game.headers.get('Black', 'Unknown')}")
        report_lines.append(f"Result: {game.headers.get('Result', '*')}")
        report_lines.append(f"PGN: {Path(pgn_path).name}")

        report_lines.append(f"Analysis depth: {self.depth}")
        report_lines.append(f"Candidate lines: {self.multipv}")

        report_lines.append("\nTACTICAL FINDINGS")
        report_lines.append("-" * 80)

        significant_count = 0

        for item in tactical_analyses:
            findings = [
                finding
                for finding in item["findings"]
                if finding
                not in [
                    "No significant tactical event detected",
                    "Played engine-recommended forcing move",
                ]
            ]

            if not findings:
                continue

            significant_count += 1

            report_lines.append(
                f"\nMove {item['move_number']} "
                f"({item['player']}): {item['played_move']}"
            )
            report_lines.append(f"Best move: {item['best_move']}")
            report_lines.append(f"Finding: {', '.join(findings)}")
            if item["fork"]:
                fork = item["fork"]

                report_lines.append(
                    f"Forking piece: {fork['attacker']} "
                    f"on {fork['attacker_square']}"
                )

                report_lines.append(
                    "Attacked targets: "
                    + ", ".join(
                        f"{target['piece']} on {target['square']}"
                        for target in fork["targets"]
                    )
                )

                report_lines.append(f"Fork type: {fork['fork_type']}")

            if item["pins"]:
                for pin in item["pins"]:
                    report_lines.append(f"Pin type: {pin['pin_type']}")

                    report_lines.append(
                        f"Attacking piece: {pin['attacker']} "
                        f"on {pin['attacker_square']}"
                    )

                    report_lines.append(
                        f"Pinned piece: {pin['pinned_piece']} "
                        f"on {pin['pinned_square']}"
                    )

                    report_lines.append(
                        f"Protected target: {pin['target_piece']} "
                        f"on {pin['target_square']}"
                    )

            if item["loss_cp"] is not None:
                report_lines.append(f"Evaluation loss: {item['loss_cp']} cp")
            elif item["mate_event"]:
                report_lines.append(f"Mate analysis: {item['mate_event']}")

            report_lines.append(
                f"Best move characteristics: " f"{', '.join(item['best_features'])}"
            )
            report_lines.append(
                f"Played move characteristics: " f"{', '.join(item['played_features'])}"
            )

            if item["opponent_reply"]:
                report_lines.append(
                    f"Engine's suggested opponent reply: " f"{item['opponent_reply']}"
                )
                report_lines.append(
                    f"Reply characteristics: "
                    f"{', '.join(item['opponent_reply_features'])}"
                )

            if item["best_line"]:
                report_lines.append(f"Best continuation: {item['best_line']}")

            if item["played_line"]:
                report_lines.append(f"Played-move continuation: {item['played_line']}")

        if significant_count == 0:
            report_lines.append("No significant tactical events were detected.")

        report_lines.append("\nTACTICAL SUMMARY")
        report_lines.append("-" * 80)

        for player in ["White", "Black"]:

            player_items = [
                item for item in tactical_analyses if item["player"] == player
            ]

            fork_candidates = sum(item["fork_detected"] for item in player_items)
            absolute_pins = sum(
                sum(pin["pin_type"] == "Absolute pin" for pin in item["pins"])
                for item in player_items
            )

            relative_pins = sum(
                sum(pin["pin_type"] == "Relative pin" for pin in item["pins"])
                for item in player_items
            )

            missed_opportunities = sum(
                "Missed forcing opportunity" in item["findings"]
                for item in player_items
            )

            allowed_responses = sum(
                "Allowed forcing response" in item["findings"] for item in player_items
            )

            missed_mates = sum(
                "Missed forced mate" in item["findings"] for item in player_items
            )

            allowed_mates = sum(
                "Allowed forced mate" in item["findings"] for item in player_items
            )

            report_lines.append(f"\n{player}:")
            report_lines.append(f"Moves analyzed: {len(player_items)}")
            report_lines.append(f"Fork candidates detected: {fork_candidates}")
            report_lines.append(f"Absolute pins detected: {absolute_pins}")
            report_lines.append(f"Relative pins detected: {relative_pins}")
            report_lines.append(f"Missed forcing opportunities: {missed_opportunities}")
            report_lines.append(f"Allowed forcing responses: {allowed_responses}")
            report_lines.append(f"Missed forced mates: {missed_mates}")
            report_lines.append(f"Allowed forced mates: {allowed_mates}")

        report_lines.append("\n" + "=" * 80)
        report_lines.append("END OF TACTICAL REPORT")
        report_lines.append("=" * 80)

        report = "\n".join(report_lines)

        print("\n" + report)

        output_dir = Path("reports")
        output_dir.mkdir(parents=True, exist_ok=True)

        report_path = output_dir / f"{Path(pgn_path).stem}_tactics.txt"

        report_path.write_text(
            report,
            encoding="utf-8",
        )

        print(f"\nTactical report saved to: {report_path}")

        return report_path
