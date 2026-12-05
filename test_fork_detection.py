import chess

from engine.tactics import TacticalAnalyzer


def test_knight_fork():
    # White knight on c3.
    # Black king on e7.
    # Black rook on c7.
    fen = "8/2r1k3/8/8/8/2N5/8/K7 w - - 0 1"

    board = chess.Board(fen)

    move = board.parse_san("Nd5+")

    result = TacticalAnalyzer.detect_fork(
        board,
        move,
    )

    print("\nTesting knight fork...")
    print("Position:")
    print(board)

    if result is None:
        raise AssertionError("Fork was not detected!")

    print("\nFork detected successfully!")
    print("Attacking piece:", result["attacker"])
    print("Attacking square:", result["attacker_square"])
    print("Fork type:", result["fork_type"])

    print("\nTargets:")

    for target in result["targets"]:
        print(f"- {target['piece']} " f"at {target['square']}")

    assert result["attacker"] == "Knight"
    assert result["gives_check"] is True

    target_squares = {target["square"] for target in result["targets"]}

    assert "e7" in target_squares
    assert "c7" in target_squares

    print("\nTEST PASSED!")


if __name__ == "__main__":
    test_knight_fork()
