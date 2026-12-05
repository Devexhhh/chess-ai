import math
from collections import Counter, defaultdict
from pathlib import Path

import chess


class ChessPerformanceAnalyzer:
    CATEGORIES = [
        "Best",
        "Excellent",
        "Good",
        "Inaccuracy",
        "Mistake",
        "Blunder",
        "Unrated",
    ]

    def __init__(self):
        pass

    @staticmethod
    def get_game_phase(board, ply):
        """
        Heuristic phase detection based on development and material.

        Opening:
            Early game while pieces are still being developed.

        Middlegame:
            Development is largely complete and sufficient material remains.

        Endgame:
            Queens are gone and remaining non-pawn material is limited.
        """

        # Count developed minor pieces.
        starting_squares = {
            chess.WHITE: {
                chess.KNIGHT: [chess.B1, chess.G1],
                chess.BISHOP: [chess.C1, chess.F1],
            },
            chess.BLACK: {
                chess.KNIGHT: [chess.B8, chess.G8],
                chess.BISHOP: [chess.C8, chess.F8],
            },
        }

        developed_minors = 0

        for color in [chess.WHITE, chess.BLACK]:
            for piece_type in [chess.KNIGHT, chess.BISHOP]:
                home_squares = starting_squares[color][piece_type]

                for square in board.pieces(piece_type, color):
                    if square not in home_squares:
                        developed_minors += 1

        # Count queens and total non-pawn material.
        queens_remaining = len(board.pieces(chess.QUEEN, chess.WHITE)) + len(
            board.pieces(chess.QUEEN, chess.BLACK)
        )

        piece_values = {
            chess.KNIGHT: 3,
            chess.BISHOP: 3,
            chess.ROOK: 5,
            chess.QUEEN: 9,
        }

        non_pawn_material = sum(
            (
                len(board.pieces(piece_type, chess.WHITE))
                + len(board.pieces(piece_type, chess.BLACK))
            )
            * value
            for piece_type, value in piece_values.items()
        )

        # Endgame: queens are exchanged and material has reduced.
        if queens_remaining == 0 and non_pawn_material <= 18:
            return "Endgame"

        # Opening: early position with incomplete minor-piece development.
        if ply <= 24 and developed_minors < 6:
            return "Opening"

        return "Middlegame"

    @staticmethod
    def calculate_percentage(count, total):
        if total == 0:
            return 0.0

        return (count / total) * 100

    def calculate_player_metrics(self, moves):
        total_moves = len(moves)

        if total_moves == 0:
            return {
                "total_moves": 0,
                "average_loss": 0.0,
                "project_accuracy": 100.0,
                "best_move_percentage": 0.0,
                "error_rate": 0.0,
                "mate_events": 0,
                "category_counts": Counter(),
                "category_percentages": {},
            }

        counts = Counter(move["classification"] for move in moves)

        # Only ordinary centipawn evaluations are included.
        cp_losses = [
            move["loss_cp"] for move in moves if move.get("loss_cp") is not None
        ]

        average_loss = sum(cp_losses) / len(cp_losses) if cp_losses else 0.0

        # This is a project-defined estimate, not Chess.com accuracy.
        project_accuracy = 100 * math.exp(-average_loss / 100)

        best_percentage = self.calculate_percentage(counts.get("Best", 0), total_moves)

        errors = (
            counts.get("Inaccuracy", 0)
            + counts.get("Mistake", 0)
            + counts.get("Blunder", 0)
        )

        error_rate = self.calculate_percentage(errors, total_moves)

        mate_events = sum(1 for move in moves if move.get("mate_event") is not None)

        category_percentages = {
            category: self.calculate_percentage(counts.get(category, 0), total_moves)
            for category in self.CATEGORIES
        }

        return {
            "total_moves": total_moves,
            "average_loss": average_loss,
            "project_accuracy": project_accuracy,
            "best_move_percentage": best_percentage,
            "error_rate": error_rate,
            "mate_events": mate_events,
            "category_counts": counts,
            "category_percentages": category_percentages,
        }

    def analyze_performance(self, game, move_analyses):
        """
        Calculate performance metrics for both players.

        The original move_analyses records are not modified.
        """
        board = game.board()
        mainline_moves = list(game.mainline_moves())

        pgn_move_count = len(mainline_moves)
        analyzed_move_count = len(move_analyses)

        print("\nDEBUG: Move count validation")
        print(f"PGN mainline moves : {pgn_move_count}")
        print(f"Analyzed moves     : {analyzed_move_count}")

        if pgn_move_count != analyzed_move_count:
            raise ValueError(
                f"Move count mismatch! "
                f"PGN contains {pgn_move_count} moves, "
                f"but analyzer produced {analyzed_move_count} analyses."
            )

        player_moves = {"White": [], "Black": []}
        phase_moves = {"White": defaultdict(list), "Black": defaultdict(list)}
        analyzed_moves = []

        for ply, (move, analysis) in enumerate(
            zip(mainline_moves, move_analyses), start=1
        ):
            if not board.is_legal(move):
                raise ValueError(f"Illegal move encountered at ply {ply}: {move}")

            player = "White" if board.turn == chess.WHITE else "Black"

            phase = self.get_game_phase(board, ply)

            # Preserve the original analysis record.
            enriched_move = {
                **analysis,
                "phase": phase,
                "ply": ply,
            }

            player_moves[player].append(enriched_move)

            phase_moves[player][phase].append(enriched_move)

            analyzed_moves.append(enriched_move)

            board.push(move)

        # Overall player metrics.
        player_metrics = {
            player: self.calculate_player_metrics(moves)
            for player, moves in player_moves.items()
        }

        # Performance by game phase.
        phase_metrics = {}

        for player in ["White", "Black"]:
            phase_metrics[player] = {}

            for phase in [
                "Opening",
                "Middlegame",
                "Endgame",
            ]:
                phase_metrics[player][phase] = self.calculate_player_metrics(
                    phase_moves[player][phase]
                )

        return {
            "players": player_metrics,
            "phases": phase_metrics,
            "analyzed_moves": analyzed_moves,
        }

    def generate_report(self, game, move_analyses, pgn_path):
        results = self.analyze_performance(game, move_analyses)

        report_lines = []

        report_lines.append("=" * 80)
        report_lines.append("CHESS PERFORMANCE ANALYTICS REPORT")
        report_lines.append("=" * 80)

        report_lines.append(f"Event: {game.headers.get('Event', 'Unknown')}")
        report_lines.append(f"Date: {game.headers.get('Date', 'Unknown')}")
        report_lines.append(f"White: {game.headers.get('White', 'Unknown')}")
        report_lines.append(f"Black: {game.headers.get('Black', 'Unknown')}")
        report_lines.append(f"Result: {game.headers.get('Result', '*')}")
        report_lines.append(f"PGN: {Path(pgn_path).name}")

        report_lines.append("\nOVERALL PLAYER PERFORMANCE")
        report_lines.append("-" * 80)

        for player in ["White", "Black"]:
            metrics = results["players"][player]

            report_lines.append(f"\n{player.upper()}")
            report_lines.append("-" * 40)

            report_lines.append(f"Moves analyzed: {metrics['total_moves']}")

            report_lines.append(
                f"Average centipawn loss: " f"{metrics['average_loss']:.1f} cp"
            )

            report_lines.append(
                f"Best move percentage: " f"{metrics['best_move_percentage']:.1f}%"
            )

            report_lines.append(f"Error rate: {metrics['error_rate']:.1f}%")

            report_lines.append("\nMove classification distribution:")

            for category in self.CATEGORIES:
                count = metrics["category_counts"].get(category, 0)

                percentage = metrics["category_percentages"][category]

                report_lines.append(
                    f"{category:<12}: " f"{count:>3} " f"({percentage:>5.1f}%)"
                )

        report_lines.append("\nPHASE-WISE PERFORMANCE")
        report_lines.append("-" * 80)

        for player in ["White", "Black"]:
            report_lines.append(f"\n{player.upper()}")

            for phase in [
                "Opening",
                "Middlegame",
                "Endgame",
            ]:
                metrics = results["phases"][player][phase]

                report_lines.append(f"\n{phase}:")

                if metrics["total_moves"] == 0:
                    report_lines.append("No moves recorded in this phase.")
                    continue

                report_lines.append(f"Moves: {metrics['total_moves']}")

                report_lines.append(
                    f"Average loss: " f"{metrics['average_loss']:.1f} cp"
                )

                report_lines.append(
                    f"Best move percentage: " f"{metrics['best_move_percentage']:.1f}%"
                )
                report_lines.append(
                    f"Project accuracy estimate: " f"{metrics['project_accuracy']:.2f}%"
                )

                report_lines.append(f"Mate-related events: {metrics['mate_events']}")

                print(
                    f"Project accuracy estimate: " f"{metrics['project_accuracy']:.2f}%"
                )

                print(f"Mate-related events: " f"{metrics['mate_events']}")
                print(f"Average centipawn loss: " f"{metrics['average_loss']:.2f} cp")

        report_lines.append("\n" + "=" * 80)
        report_lines.append("END OF PERFORMANCE REPORT")
        report_lines.append("=" * 80)

        report = "\n".join(report_lines)

        print("\n" + report)

        output_dir = Path("reports")
        output_dir.mkdir(parents=True, exist_ok=True)

        report_path = output_dir / f"{Path(pgn_path).stem}_performance.txt"

        report_path.write_text(report, encoding="utf-8")

        print(f"\nPerformance report saved to: {report_path}")

        return report_path
