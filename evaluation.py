"""
Static evaluation function (report Section 3.2, Step 2).

Score = material + piece-square-table (PST) bonuses, returned in centipawns
from the point of view of the SIDE TO MOVE (negamax convention).

Material values follow the report: P=100, N=320, B=330, R=500, Q=900.
Piece-square tables are the widely used "Simplified Evaluation Function"
tables (Tomasz Michniewski, Chess Programming Wiki), written from White's
point of view with rank 8 on the first row, exactly as you would see the
board printed.  Black uses the same tables mirrored vertically.
"""
import chess

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

# ---- Piece-square tables (visual layout: a8..h8 first, a1..h1 last) ----
PAWN_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
]
KNIGHT_PST = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
]
BISHOP_PST = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
]
ROOK_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  0,  5,  5,  0,  0,  0,
]
QUEEN_PST = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20,
]
KING_MG_PST = [
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20,
]
KING_EG_PST = [
    -50,-40,-30,-20,-20,-30,-40,-50,
    -30,-20,-10,  0,  0,-10,-20,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-30,  0,  0,  0,  0,-30,-30,
    -50,-30,-30,-30,-30,-30,-30,-50,
]

PST = {
    chess.PAWN: PAWN_PST,
    chess.KNIGHT: KNIGHT_PST,
    chess.BISHOP: BISHOP_PST,
    chess.ROOK: ROOK_PST,
    chess.QUEEN: QUEEN_PST,
}


def _pst_index(square: int, color: bool) -> int:
    """Map a python-chess square (a1=0 .. h8=63) to an index into the visual tables."""
    # For White, the table row 0 is rank 8, so flip the rank (square ^ 56).
    # For Black, the board is seen from the other side, so use the square as-is.
    return chess.square_mirror(square) if color == chess.WHITE else square


def is_endgame(board: chess.Board) -> bool:
    """Endgame if no queens, or every side with a queen has at most one minor piece besides."""
    queens = board.pieces(chess.QUEEN, chess.WHITE) | board.pieces(chess.QUEEN, chess.BLACK)
    if not queens:
        return True
    for color in (chess.WHITE, chess.BLACK):
        if board.pieces(chess.QUEEN, color):
            minors = len(board.pieces(chess.KNIGHT, color)) + len(board.pieces(chess.BISHOP, color))
            rooks = len(board.pieces(chess.ROOK, color))
            if rooks > 0 or minors > 1:
                return False
    return True


def evaluate_material(board: chess.Board) -> int:
    """Material only, from White's point of view."""
    score = 0
    for piece_type, value in PIECE_VALUES.items():
        score += value * (len(board.pieces(piece_type, chess.WHITE))
                          - len(board.pieces(piece_type, chess.BLACK)))
    return score


def evaluate_white(board: chess.Board, use_pst: bool = True) -> int:
    """Material (+ optional PST) score from White's point of view, in centipawns."""
    score = evaluate_material(board)
    if not use_pst:
        return score

    king_table = KING_EG_PST if is_endgame(board) else KING_MG_PST
    for color, sign in ((chess.WHITE, 1), (chess.BLACK, -1)):
        for piece_type, table in PST.items():
            for sq in board.pieces(piece_type, color):
                score += sign * table[_pst_index(sq, color)]
        king_sq = board.king(color)
        if king_sq is not None:
            score += sign * king_table[_pst_index(king_sq, color)]
    return score


def evaluate(board: chess.Board, use_pst: bool = True) -> int:
    """Score from the side-to-move's point of view (used by negamax)."""
    s = evaluate_white(board, use_pst)
    return s if board.turn == chess.WHITE else -s
