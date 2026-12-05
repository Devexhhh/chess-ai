import chess
import chess.engine

ENGINE_PATH = r".\stockfish\stockfish.exe"


def play_game():
    board = chess.Board()

    engine = chess.engine.SimpleEngine.popen_uci(ENGINE_PATH)

    try:
        print("Starting a game against Stockfish.")
        print("You play White; Stockfish plays Black.\n")

        while not board.is_game_over():
            print(board)
            print()

            if board.turn == chess.WHITE:
                # Human player's turn
                move_text = input("Your move (SAN or UCI): ").strip()

                try:
                    try:
                        move = board.parse_san(move_text)
                    except ValueError:
                        move = chess.Move.from_uci(move_text)

                    if move not in board.legal_moves:
                        print("Illegal move. Try again.\n")
                        continue

                    board.push(move)

                except ValueError:
                    print("Invalid move notation. Try again.\n")

            else:
                # Stockfish's turn
                result = engine.play(
                    board,
                    chess.engine.Limit(time=1.0),
                )

                print("Stockfish plays:", board.san(result.move))
                board.push(result.move)

            print()

        print(board)
        print("\nGame over:", board.result())
        print(board.outcome())

    finally:
        engine.quit()


if __name__ == "__main__":
    play_game()