import chess
import chess.engine

ENGINE_PATH = r".\stockfish\stockfish.exe"

def main():
    board = chess.Board()
    engine = chess.engine.SimpleEngine.popen_uci(ENGINE_PATH)

    try:
        print("Stockfish initialized successfully!")
        print("\nInitial board: ")
        print(board)
        print()

        result = engine.analyse(
            board,
            chess.engine.Limit(time=1.0),
        )

        print("Evaluation: ", result["score"].white())
        print("Principal variation: ", result.get("pv", []))

        move = engine.play(
            board,
            chess.engine.Limit(time=1.0),
        ).move

        print("\n Stockfish recommends: ", board.san(move))
        print("UCI move: ", move.uci())

    finally:
        engine.quit()

if __name__ == "__main__":
    main()