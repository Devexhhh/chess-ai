import chess

from engine.tactics import TacticalAnalyzer


def test_absolute_pin():
    """
    Test an absolute pin:
    White's rook pins Black's bishop against its king.
    """

    fen = "4k3/8/4b3/8/4N3/8/8/K3R3 w - - 0 1"

    board = chess.Board(fen)
    move = board.parse_san("Nf6+")

    pins = TacticalAnalyzer.detect_pin(board, move)

    print("\nTEST 1: ABSOLUTE PIN")
    print(board)

    assert len(pins) == 1, f"Expected 1 pin, got {len(pins)}"

    pin = pins[0]

    assert pin["pin_type"] == "Absolute pin"
    assert pin["attacker"] == "Rook"
    assert pin["attacker_square"] == "e1"
    assert pin["pinned_piece"] == "Bishop"
    assert pin["pinned_square"] == "e6"
    assert pin["target_piece"] == "King"
    assert pin["target_square"] == "e8"

    print("\nAbsolute pin detected successfully!")
    print(pin)


def test_relative_pin():
    """
    Test a relative pin:
    White's rook pins Black's rook against its queen.
    """

    fen = "k3q3/8/4r3/8/4N3/8/8/K3R3 w - - 0 1"

    board = chess.Board(fen)
    move = board.parse_san("Nf6")

    pins = TacticalAnalyzer.detect_pin(board, move)

    print("\nTEST 2: RELATIVE PIN")
    print(board)

    assert len(pins) == 1, f"Expected 1 pin, got {len(pins)}"

    pin = pins[0]

    assert pin["pin_type"] == "Relative pin"
    assert pin["attacker"] == "Rook"
    assert pin["attacker_square"] == "e1"
    assert pin["pinned_piece"] == "Rook"
    assert pin["pinned_square"] == "e6"
    assert pin["target_piece"] == "Queen"
    assert pin["target_square"] == "e8"

    print("\nRelative pin detected successfully!")
    print(pin)


if __name__ == "__main__":
    test_absolute_pin()
    test_relative_pin()

    print("\nALL PIN DETECTION TESTS PASSED!")
