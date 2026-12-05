
from engine.game_manager import ChessGameManager


ENGINE_PATH = "stockfish/stockfish.exe"


def main():

    manager = ChessGameManager(
        engine_path=ENGINE_PATH,

        white_difficulty="beginner",
        black_difficulty="advanced",

        max_moves=100
    )

    manager.play()


if __name__ == "__main__":
    main()
