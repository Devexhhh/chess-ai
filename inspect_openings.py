
import csv
from pathlib import Path

import chess
import chess.pgn
import io


OPENINGS_DIR = Path("openings")

TARGET_MOVES = [
    "e2e4",
    "c7c5",
    "g1f3",
    "d7d6",
    "d2d4",
    "c5d4",
    "f3d4",
    "b8c6",
]


def inspect_database():

    print("Searching opening database...\n")

    target_board = chess.Board()

    for uci in TARGET_MOVES:
        target_board.push_uci(uci)

    target_fen = " ".join(
        target_board.fen(en_passant="legal").split()[:4]
    )

    print("Target position after 4...Nc6:")
    print(target_fen)
    print("\nMatching database records:\n")

    matches = 0

    for file_path in sorted(OPENINGS_DIR.glob("*.tsv")):

        with file_path.open(
            "r",
            encoding="utf-8",
            newline=""
        ) as file:

            reader = csv.DictReader(file, delimiter="\t")

            for row in reader:

                pgn_text = row.get("pgn", "").strip()

                game = chess.pgn.read_game(
                    io.StringIO(pgn_text)
                )

                if game is None:
                    continue

                board = game.board()

                for move in game.mainline_moves():

                    board.push(move)

                    current_fen = " ".join(
                        board.fen(en_passant="legal").split()[:4]
                    )

                    if current_fen == target_fen:

                        matches += 1

                        print(
                            f"ECO: {row['eco']} | "
                            f"Opening: {row['name']}"
                        )

                        print(f"PGN: {pgn_text}\n")
                        break

    if matches == 0:
        print("No matching position found in the database.")

    print(f"\nTotal matching records: {matches}")


if __name__ == "__main__":
    inspect_database()
