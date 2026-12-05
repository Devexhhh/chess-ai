from pathlib import Path

from engine.analyzer import ChessAnalyzer
from engine.performance import ChessPerformanceAnalyzer
from engine.tactics import TacticalAnalyzer

ENGINE_PATH = "stockfish/stockfish.exe"
GAMES_DIR = Path("games")


def get_latest_game():
    pgn_files = list(GAMES_DIR.glob("*.pgn"))

    if not pgn_files:
        raise FileNotFoundError(
            "No PGN games found. Run main.py to generate a game first."
        )

    return max(
        pgn_files,
        key=lambda file: file.stat().st_mtime,
    )


def main():
    latest_game = get_latest_game()

    print("\n" + "=" * 60)
    print("PHASE 1: MOVE-BY-MOVE ANALYSIS")
    print("=" * 60)

    analyzer = ChessAnalyzer(
        engine_path=ENGINE_PATH,
        depth=15,
    )

    game, move_analyses = analyzer.analyze_pgn(latest_game)

    analyzer.generate_report(
        game=game,
        move_analyses=move_analyses,
        pgn_path=latest_game,
    )

    print("\n" + "=" * 60)
    print("PHASE 2: PERFORMANCE ANALYSIS")
    print("=" * 60)

    performance_analyzer = ChessPerformanceAnalyzer()

    performance_analyzer.generate_report(
        game=game,
        move_analyses=move_analyses,
        pgn_path=latest_game,
    )

    print("\n" + "=" * 60)
    print("PHASE 3: TACTICAL ANALYSIS")
    print("=" * 60)

    tactical_analyzer = TacticalAnalyzer(
        engine_path=ENGINE_PATH,
        depth=15,
        multipv=3,
        significant_loss_cp=80,
    )

    tactical_game, tactical_analyses = tactical_analyzer.analyze_pgn(latest_game)

    tactical_analyzer.generate_report(
        game=tactical_game,
        tactical_analyses=tactical_analyses,
        pgn_path=latest_game,
    )


if __name__ == "__main__":
    main()
