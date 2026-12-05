from pathlib import Path

from engine.opening_book import OpeningRecognizer

GAMES_DIR = Path("games")


def get_latest_game():
    pgn_files = list(GAMES_DIR.glob("*.pgn"))

    if not pgn_files:
        raise FileNotFoundError("No PGN games found. Run main.py first.")

    return max(pgn_files, key=lambda file: file.stat().st_mtime)


def print_matched_moves(moves):
    if not moves:
        print("No completed opening sequence matched.")
        return

    for i in range(0, len(moves), 2):
        move_number = (i // 2) + 1
        white_move = moves[i]

        if i + 1 < len(moves):
            black_move = moves[i + 1]
            print(f"{move_number:>2}. " f"{white_move:<8} {black_move}")
        else:
            print(f"{move_number:>2}. {white_move}")


def main():
    latest_game = get_latest_game()

    print("\nInitializing opening recognizer...")

    recognizer = OpeningRecognizer(openings_dir="openings")

    result = recognizer.recognize_pgn(latest_game)

    print("\n" + "=" * 70)
    print("CHESS OPENING RECOGNITION REPORT")
    print("=" * 70)

    print(f"Game: {result['pgn']}")

    print("\nCONFIRMED OPENING")
    print("-" * 70)

    if result["recognized"]:
        print(f"Opening: {result['name']}")
        print(f"Opening family: {result['family']}")
        print(f"ECO Code: {result['eco']}")
        print(f"Confirmed through: {result['matched_plies']} plies")
    elif result["status"] == "ambiguous":
        print(f"Opening family: {result['family'] or 'Unresolved'}")
        print(f"Classification: {result['name']}")
        print(f"ECO Code: {result['eco'] or 'Ambiguous'}")
        print("Multiple database entries share this completed position.")

        print("\nPossible classifications:")
        for candidate in result["candidates"]:
            print(f"- {candidate['eco']} | {candidate['name']}")
    else:
        print("No completed opening entry could be confirmed.")

    print("\nMATCHED OPENING MOVES")
    print("-" * 70)
    print_matched_moves(result["matched_moves"])
    print("\nCANONICAL DATABASE OPENING LINE")
    print("-" * 70)

    reference_moves = recognizer.convert_uci_to_san(result["reference_moves"])

    print_matched_moves(reference_moves)

    print("\nTRANSPOSITION")
    print("-" * 70)

    if result["transposition"]:
        print("Detected: the completed opening position was reached")
        print("through a different move sequence.")
    else:
        print("Not detected.")

    print("\nDATABASE COVERAGE")
    print("-" * 70)
    print("Consecutive positions covered: " f"{result['coverage_plies']} plies")

    deviation = result["deviation"]

    if deviation:
        print(
            "First position outside database coverage after: " f"{deviation['label']}"
        )
        print(f"Player: {deviation['player']}")
        print(f"Move UCI: {deviation['uci']}")
    else:
        print("All played positions were found in the opening database.")

    print("=" * 70)


if __name__ == "__main__":
    main()
