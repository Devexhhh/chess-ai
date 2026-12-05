# engine/analyzer.py

from collections import Counter
from pathlib import Path

import chess
import chess.engine
import chess.pgn


class ChessAnalyzer:
    def __init__(self, engine_path, time_limit=0.5, depth=None):
        self.engine_path = str(Path(engine_path).resolve())
        self.time_limit = time_limit
        self.depth = depth

        if not Path(self.engine_path).exists():
            raise FileNotFoundError(
                f"Stockfish executable not found: {self.engine_path}"
            )

    def get_analysis_limit(self):
        if self.depth is not None:
            return chess.engine.Limit(depth=self.depth)

        return chess.engine.Limit(time=self.time_limit)

    def classify_move(self, loss_cp):
        """
        Classify a move using approximate centipawn-loss thresholds.

        These are project-defined heuristics, not official Chess.com ratings.
        """
        if loss_cp <= 20:
            return "Excellent"
        elif loss_cp <= 50:
            return "Good"
        elif loss_cp <= 100:
            return "Inaccuracy"
        elif loss_cp <= 200:
            return "Mistake"
        else:
            return "Blunder"

    def compare_evaluations(self, best_score, played_score):
        """
        Compare two evaluations from the moving player's perspective.

        Centipawn loss is calculated only when both evaluations
        are ordinary centipawn scores. Mate situations are handled
        separately instead of being converted into arbitrary CP values.
        """

        best_is_mate = best_score.is_mate()
        played_is_mate = played_score.is_mate()

        # The best move gives the player a forced mate,
        # but the played move does not preserve that winning mate.
        if best_is_mate and best_score.mate() > 0:
            if not played_is_mate or played_score.mate() < 0:
                return {
                    "loss_cp": None,
                    "classification": "Blunder",
                    "mate_event": "Missed forced mate",
                    "mate_distance_loss": None,
                }

        # The played move allows the opponent to force checkmate.
        if played_is_mate and played_score.mate() < 0:
            if not best_is_mate or best_score.mate() >= 0:
                return {
                    "loss_cp": None,
                    "classification": "Blunder",
                    "mate_event": "Allowed forced mate",
                    "mate_distance_loss": None,
                }

        # Both evaluations are ordinary centipawn evaluations.
        if not best_is_mate and not played_is_mate:
            best_cp = best_score.score()
            played_cp = played_score.score()

            loss_cp = max(0, best_cp - played_cp)

            return {
                "loss_cp": loss_cp,
                "classification": self.classify_move(loss_cp),
                "mate_event": None,
                "mate_distance_loss": None,
            }

        # Both evaluations indicate mate. Compare the distance
        # to mate when the mate has the same outcome.
        if best_is_mate and played_is_mate:
            best_mate = best_score.mate()
            played_mate = played_score.mate()

            if best_mate > 0 and played_mate > 0:
                distance_loss = max(0, played_mate - best_mate)
            elif best_mate < 0 and played_mate < 0:
                distance_loss = max(0, abs(best_mate) - abs(played_mate))
            else:
                distance_loss = None

            if best_mate * played_mate < 0:
                return {
                    "loss_cp": None,
                    "classification": "Blunder",
                    "mate_event": "Changed forced-mate outcome",
                    "mate_distance_loss": None,
                }

            if distance_loss is not None and distance_loss > 0:
                classification = "Inaccuracy" if distance_loss <= 2 else "Mistake"
            else:
                classification = "Best"

            return {
                "loss_cp": None,
                "classification": classification,
                "mate_event": "Mate distance comparison",
                "mate_distance_loss": distance_loss,
            }

        # A mate score was found in only one search, but it does not
        # represent a missed win or a newly allowed forced mate.
        return {
            "loss_cp": None,
            "classification": "Unrated",
            "mate_event": "Inconclusive mate comparison",
            "mate_distance_loss": None,
        }

    def configure_analysis_engine(self, engine):
        """
        Configure the analysis engine to use maximum available strength.
        This is independent of the difficulty settings used in game_manager.py.
        """
        options = engine.options

        settings = {}

        if "Skill Level" in options:
            settings["Skill Level"] = 20

        if "UCI_LimitStrength" in options:
            settings["UCI_LimitStrength"] = False

        if settings:
            engine.configure(settings)

    def analyze_pgn(self, pgn_path):
        pgn_path = Path(pgn_path)

        if not pgn_path.exists():
            raise FileNotFoundError(f"PGN file not found: {pgn_path}")

        with pgn_path.open("r", encoding="utf-8") as pgn_file:
            game = chess.pgn.read_game(pgn_file)

        if game is None:
            raise ValueError(f"No valid chess game found in: {pgn_path}")

        board = game.board()
        move_analyses = []

        engine = chess.engine.SimpleEngine.popen_uci(self.engine_path)

        try:
            self.configure_analysis_engine(engine)

            print("\nStarting chess analysis...")
            print(f"PGN: {pgn_path.name}")
            print(f"Analysis time per position: {self.time_limit}s")
            print("Analysis engine: Stockfish (maximum available strength)\n")

            for move_number, move in enumerate(game.mainline_moves(), start=1):
                mover = board.turn
                player = "White" if mover == chess.WHITE else "Black"

                played_move = board.san(move)

                # 1. Analyze the position without restricting the move.
                best_info = engine.analyse(board, self.get_analysis_limit())

                best_move = best_info["pv"][0]
                best_move_san = board.san(best_move)

                # 2. Analyze the same position, forcing the actual move.
                played_info = engine.analyse(
                    board, self.get_analysis_limit(), root_moves=[move]
                )

                # 3. Convert both evaluations to the mover's perspective.
                best_score = best_info["score"].pov(mover)
                played_score = played_info["score"].pov(mover)

                comparison = self.compare_evaluations(best_score, played_score)
                if move == best_move:
                    comparison["loss_cp"] = 0
                    comparison["classification"] = "Best"

                analysis = {
                    "move_number": move_number,
                    "player": player,
                    "played_move": played_move,
                    "best_move": best_move_san,
                    "loss_cp": comparison["loss_cp"],
                    "classification": comparison["classification"],
                    "mate_event": comparison["mate_event"],
                    "mate_distance_loss": comparison["mate_distance_loss"],
                    "before_eval": str(best_score),
                    "played_eval": str(played_score),
                }

                loss_display = (
                    f"{analysis['loss_cp']} cp"
                    if analysis["loss_cp"] is not None
                    else "Mate/NA"
                )

                print(
                    f"{move_number:>3}. {player:<5} | "
                    f"Played: {played_move:<7} | "
                    f"Best: {best_move_san:<7} | "
                    f"Loss: {loss_display:<10} | "
                    f"{analysis['classification']}"
                )

                # IMPORTANT: Store the analysis before moving to the next position.
                move_analyses.append(analysis)

                # Move to the next position in the actual game.
                board.push(move)

        finally:
            engine.quit()

        return game, move_analyses

    def generate_report(self, game, move_analyses, pgn_path):
        report_lines = []

        report_lines.append("=" * 75)
        report_lines.append("CHESS GAME ANALYSIS REPORT")
        report_lines.append("=" * 75)

        report_lines.append(f"Event: {game.headers.get('Event', 'Unknown')}")
        report_lines.append(f"Date: {game.headers.get('Date', 'Unknown')}")
        report_lines.append(f"White: {game.headers.get('White', 'Unknown')}")
        report_lines.append(f"Black: {game.headers.get('Black', 'Unknown')}")
        report_lines.append(f"Result: {game.headers.get('Result', '*')}")
        report_lines.append(f"PGN: {Path(pgn_path).name}")

        report_lines.append("\nMOVE-BY-MOVE ANALYSIS")
        report_lines.append("-" * 75)

        report_lines.append(
            f"{'No.':<5}{'Player':<9}{'Played':<10}"
            f"{'Best':<10}{'Loss (cp)':<13}{'Classification'}"
        )

        report_lines.append("-" * 75)

        for move in move_analyses:
            report_lines.append(
                f"{move['move_number']:<5}"
                f"{move['player']:<9}"
                f"{move['played_move']:<10}"
                f"{move['best_move']:<10}"
                f"{move['loss_cp']:<13}"
                f"{move['classification']}"
            )

        report_lines.append("\nPLAYER PERFORMANCE SUMMARY")
        report_lines.append("-" * 75)

        categories = [
            "Best",
            "Excellent",
            "Good",
            "Inaccuracy",
            "Mistake",
            "Blunder",
            "Unrated",
        ]

        for player in ["White", "Black"]:
            player_moves = [move for move in move_analyses if move["player"] == player]

            counts = Counter(move["classification"] for move in player_moves)

            cp_losses = [
                move["loss_cp"] for move in player_moves if move["loss_cp"] is not None
            ]

            total_loss = sum(cp_losses)

            average_loss = total_loss / len(cp_losses) if cp_losses else 0

            average_loss = total_loss / len(player_moves) if player_moves else 0

            report_lines.append(f"\n{player}:")
            report_lines.append(f"Moves analyzed: {len(player_moves)}")
            report_lines.append(f"Average evaluation loss: {average_loss:.1f} cp")

            for category in categories:
                report_lines.append(f"{category:<12}: {counts.get(category, 0)}")

        report_lines.append("\n" + "=" * 75)
        report_lines.append("END OF REPORT")
        report_lines.append("=" * 75)

        report = "\n".join(report_lines)

        print("\n" + report)

        # Save the report without modifying the original PGN.
        output_dir = Path("reports")
        output_dir.mkdir(parents=True, exist_ok=True)

        report_path = output_dir / f"{Path(pgn_path).stem}_analysis.txt"
        report_path.write_text(report, encoding="utf-8")

        print(f"\nAnalysis report saved to: {report_path}")

        return report_path
