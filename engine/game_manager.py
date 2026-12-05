
import chess
import chess.engine
import chess.pgn

from pathlib import Path
from datetime import datetime
from engine.config import get_difficulty


class ChessGameManager:

    def __init__(
    self,
    engine_path,
    white_difficulty="advanced",
    black_difficulty="advanced",
    max_moves=200
    ):
        self.engine_path = str(Path(engine_path).resolve())

        self.white_config = get_difficulty(white_difficulty)
        self.black_config = get_difficulty(black_difficulty)

        self.white_time = self.white_config["time_limit"]
        self.black_time = self.black_config["time_limit"]

        self.max_moves = max_moves

        self.board = chess.Board()
        self.game = chess.pgn.Game()

        self.game.headers["Event"] = "Autonomous Chess Match"
        self.game.headers["Date"] = datetime.now().strftime("%Y.%m.%d")
        self.game.headers["White"] = "Stockfish White"
        self.game.headers["Black"] = "Stockfish Black"

        self.game.headers["WhiteSkill"] = str(
            self.white_config["skill_level"]
        )
        self.game.headers["BlackSkill"] = str(
            self.black_config["skill_level"]
        )

        self.node = self.game

    def configure_engine(self, engine, config):
        options = engine.options
        if "Skill Level" not in options:
            raise RuntimeError(
                "This Stockfish build does not support Skill Level."
            )

        engine.configure({
            "Skill Level": config["skill_level"]
    })


    def play(self):

        print("\nStarting autonomous chess match!\n")

        white = chess.engine.SimpleEngine.popen_uci(
            self.engine_path
        )

        black = chess.engine.SimpleEngine.popen_uci(
            self.engine_path
        )

        self.configure_engine(black, self.black_config)

        print(
            f"White Skill Level: "
            f"{self.white_config['skill_level']}"
        )

        print(
            f"Black Skill Level: "
            f"{self.black_config['skill_level']}"
        )

        try:
            while not self.board.is_game_over(claim_draw=True):

                if self.board.fullmove_number > self.max_moves:
                    print("Maximum move limit reached.")
                    break

                if self.board.turn == chess.WHITE:
                    engine = white
                    time_limit = self.white_time
                    player = "WHITE"
                else:
                    engine = black
                    time_limit = self.black_time
                    player = "BLACK"

                result = engine.play(
                    self.board,
                    chess.engine.Limit(time=time_limit)
                )

                move = result.move

                san_move = self.board.san(move)

                print(
                    f"Move {self.board.fullmove_number} "
                    f"{player}: {san_move}"
                )

                self.board.push(move)

                self.node = self.node.add_variation(move)

            outcome = self.board.outcome(claim_draw=True)

            if outcome:
                self.game.headers["Result"] = self.board.result(claim_draw=True)
                self.game.headers["Termination"] = str(outcome.termination)
                print("\nGame Result:", self.board.result(claim_draw=True))
                print("Termination:", outcome.termination)
            else:
                self.game.headers["Result"] = "*"
                print("\nGame stopped at move limit.")

            print("\nFinal Board:")
            print(self.board)

            self.save_game()

        finally:
            white.quit()
            black.quit()

    def save_game(self):

        output_dir = Path("games")
        output_dir.mkdir(exist_ok=True)

        filename = (
            datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".pgn"
        )

        output_path = output_dir / filename

        with output_path.open("w", encoding="utf-8") as file:
            exporter = chess.pgn.FileExporter(file)
            self.game.accept(exporter)

        print(f"\nGame saved to: {output_path}")
