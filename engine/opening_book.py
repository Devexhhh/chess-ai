import csv
import io
from pathlib import Path

import chess
import chess.pgn


class OpeningRecognizer:
    @staticmethod
    def convert_uci_to_san(uci_moves):
        board = chess.Board()
        san_moves = []

        for uci in uci_moves:
            move = chess.Move.from_uci(uci)
            san_moves.append(board.san(move))
            board.push(move)

        return san_moves

    def __init__(self, openings_dir="openings"):
        self.openings_dir = Path(openings_dir)

        # Contains positions appearing anywhere in the opening database.
        # Used only to measure database coverage.
        self.position_index = set()

        # Contains only completed opening positions.
        # Used to identify actual openings.
        self.terminal_position_index = {}

        if not self.openings_dir.exists():
            raise FileNotFoundError(
                f"Opening database directory not found: {self.openings_dir}"
            )

        self.load_database()

    @staticmethod
    def get_position_key(board):
        """
        Create a position key using:
        - Piece placement
        - Side to move
        - Castling rights
        - Legal en-passant square

        Halfmove and fullmove counters are intentionally excluded.
        """
        return " ".join(board.fen(en_passant="legal").split()[:4])

    @staticmethod
    def get_opening_family(name):
        """
        Extract the general opening family.

        Example:
        Sicilian Defense: Najdorf Variation
        becomes:
        Sicilian Defense
        """
        return name.split(":")[0].strip()

    def load_database(self):
        files = sorted(self.openings_dir.glob("*.tsv"))

        if not files:
            raise FileNotFoundError(
                f"No TSV opening files found in {self.openings_dir}"
            )

        loaded = 0
        skipped = 0

        print("\nLoading opening database...")

        for file_path in files:
            with file_path.open("r", encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file, delimiter="\t")

                for row in reader:
                    try:
                        eco = row["eco"].strip()
                        name = row["name"].strip()
                        pgn_text = row["pgn"].strip()

                        opening_game = chess.pgn.read_game(io.StringIO(pgn_text))

                        if opening_game is None:
                            skipped += 1
                            continue

                        board = opening_game.board()
                        source_moves = tuple(
                            move.uci() for move in opening_game.mainline_moves()
                        )

                        if not source_moves:
                            skipped += 1
                            continue

                        # Replay the opening line and index every position.
                        for move in opening_game.mainline_moves():
                            board.push(move)

                            position_key = self.get_position_key(board)
                            self.position_index.add(position_key)

                        # The final position is the completed opening endpoint.
                        terminal_key = self.get_position_key(board)

                        record = {
                            "eco": eco,
                            "name": name,
                            "plies": len(source_moves),
                            "moves": source_moves,
                        }

                        self.terminal_position_index.setdefault(
                            terminal_key, []
                        ).append(record)

                        loaded += 1

                    except (KeyError, ValueError, AttributeError, TypeError):
                        skipped += 1

        if not self.terminal_position_index:
            raise RuntimeError("No valid opening records could be loaded.")

        print(f"Opening records loaded: {loaded}")
        print(f"Indexed positions: {len(self.position_index)}")
        print("Completed opening positions: " f"{len(self.terminal_position_index)}")

        if skipped:
            print(f"Records skipped: {skipped}")

    @staticmethod
    def resolve_candidates(candidates):
        """
        Resolve records that lead to the same completed position.

        If all matching records agree on the ECO and name, the opening
        can be identified. Otherwise, report an ambiguous classification.
        """
        unique_records = {}

        for record in candidates:
            key = (record["eco"], record["name"])
            unique_records[key] = record

        records = list(unique_records.values())

        if len(records) == 1:
            return {
                "status": "identified",
                "eco": records[0]["eco"],
                "name": records[0]["name"],
                "family": OpeningRecognizer.get_opening_family(records[0]["name"]),
                "candidates": records,
            }

        families = {
            OpeningRecognizer.get_opening_family(record["name"]) for record in records
        }

        common_family = next(iter(families)) if len(families) == 1 else None

        ecos = {record["eco"] for record in records}
        common_eco = next(iter(ecos)) if len(ecos) == 1 else None

        return {
            "status": "ambiguous",
            "eco": common_eco,
            "name": "Ambiguous opening variation",
            "family": common_family,
            "candidates": records,
        }

    def recognize(self, game):
        board = game.board()

        actual_uci = []
        actual_san = []

        best_match = None

        # Database coverage is tracked separately from opening identity.
        coverage_plies = 0
        first_unmatched = None

        for move in game.mainline_moves():
            mover = board.turn
            move_number = board.fullmove_number

            player = "White" if mover == chess.WHITE else "Black"
            san_move = board.san(move)

            move_label = (
                f"{move_number}." if mover == chess.WHITE else f"{move_number}..."
            ) + san_move

            actual_uci.append(move.uci())
            actual_san.append(san_move)

            board.push(move)

            current_plies = len(actual_uci)
            current_position = self.get_position_key(board)

            # -------------------------------------------------
            # 1. Track database position coverage.
            # -------------------------------------------------
            if current_position in self.position_index:
                if first_unmatched is None:
                    coverage_plies = current_plies
            elif first_unmatched is None:
                first_unmatched = {
                    "label": move_label,
                    "player": player,
                    "uci": move.uci(),
                    "plies": current_plies,
                }

            # -------------------------------------------------
            # 2. Check whether a completed opening ends here.
            # -------------------------------------------------
            candidates = self.terminal_position_index.get(current_position, [])

            if not candidates:
                continue

            actual_sequence = tuple(actual_uci)

            # Prefer an exact move-sequence match.
            exact_candidates = [
                record for record in candidates if record["moves"] == actual_sequence
            ]

            if exact_candidates:
                matched_candidates = exact_candidates
                is_transposition = False
            else:
                # Same final position, but a different move sequence.
                matched_candidates = candidates
                is_transposition = True

            resolved = self.resolve_candidates(matched_candidates)

            best_match = {
                **resolved,
                "matched_plies": current_plies,
                "matched_moves": list(actual_san),
                "transposition": is_transposition,
                # Store the canonical database move sequence.
                "reference_moves": list(matched_candidates[0]["moves"]),
            }

        # -----------------------------------------------------
        # 3. Build the final result.
        # -----------------------------------------------------
        if best_match is None:
            result = {
                "recognized": False,
                "status": "unidentified",
                "eco": None,
                "name": "Unknown Opening",
                "family": None,
                "matched_plies": 0,
                "matched_moves": [],
                "transposition": False,
                "candidates": [],
                "reference_moves": [],
            }
        else:
            result = {
                "recognized": best_match["status"] == "identified",
                "status": best_match["status"],
                "eco": best_match["eco"],
                "name": best_match["name"],
                "family": best_match["family"],
                "matched_plies": best_match["matched_plies"],
                "matched_moves": best_match["matched_moves"],
                "transposition": best_match["transposition"],
                "candidates": [
                    {
                        "eco": candidate["eco"],
                        "name": candidate["name"],
                        "moves": list(candidate["moves"]),
                    }
                    for candidate in best_match["candidates"]
                ],
                "reference_moves": best_match["reference_moves"],
            }

        result["coverage_plies"] = coverage_plies
        result["deviation"] = first_unmatched

        return result

    def recognize_pgn(self, pgn_path):
        pgn_path = Path(pgn_path)

        if not pgn_path.exists():
            raise FileNotFoundError(f"PGN file not found: {pgn_path}")

        with pgn_path.open("r", encoding="utf-8") as file:
            game = chess.pgn.read_game(file)

        if game is None:
            raise ValueError(f"No valid chess game found in {pgn_path}")

        result = self.recognize(game)
        result["pgn"] = pgn_path.name

        return result
