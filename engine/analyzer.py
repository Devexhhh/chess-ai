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

        return self.get_analysis_limit()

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

            for move_number, move in enumerate(
                game.mainline_moves(), start=1
            ):
                mover = board.turn
                player = "White" if mover == chess.WHITE else "Black"

                played_move = board.san(move)

                # 1. Analyze the position without restricting the move.
                best_info = engine.analyse(
                    board,
                    self.get_analysis_limit()
                )

                best_move = best_info["pv"][0]
                best_move_san = board.san(best_move)

                # 2. Analyze the same position, forcing the actual move.
                played_info = engine.analyse(
                    board,
                    self.get_analysis_limit(),
                    root_moves=[move]
                )

                # 3. Convert both evaluations to the mover's perspective.
                best_score = best_info["score"].pov(mover)
                played_score = played_info["score"].pov(mover)

                best_cp = best_score.score(mate_score=100000)
                played_cp = played_score.score(mate_score=100000)

                # 4. Calculate approximate evaluation loss.
                loss_cp = max(0, best_cp - played_cp)

                if move == best_move:
                    loss_cp = 0
                    classification = "Best"
                else:
                    classification = self.classify_move(loss_cp)

                analysis = {
                    "move_number": move_number,
                    "player": player,
                    "played_move": played_move,
                    "best_move": best_move_san,
                    "loss_cp": loss_cp,
                    "classification": classification,
                    "before_eval": str(best_score),
                    "played_eval": str(played_score),
                }

                move_analyses.append(analysis)

                print(
                    f"{move_number:>3}. {player:<5} | "
                    f"Played: {played_move:<7} | "
                    f"Best: {best_move_san:<7} | "
                    f"Loss: {loss_cp:>5} cp | "
                    f"{classification}"
                )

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

        categories = ["Best", "Excellent", "Good", "Inaccuracy", "Mistake", "Blunder"]

        for player in ["White", "Black"]:
            player_moves = [
                move for move in move_analyses
                if move["player"] == player
            ]

            counts = Counter(
                move["classification"] for move in player_moves
            )

            total_loss = sum(move["loss_cp"] for move in player_moves)

            average_loss = (
                total_loss / len(player_moves)
                if player_moves else 0
            )

            report_lines.append(f"\n{player}:")
            report_lines.append(f"Moves analyzed: {len(player_moves)}")
            report_lines.append(f"Average evaluation loss: {average_loss:.1f} cp")

            for category in categories:
                report_lines.append(
                    f"{category:<12}: {counts.get(category, 0)}"
                )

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