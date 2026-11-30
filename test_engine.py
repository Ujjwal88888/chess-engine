"""Correctness tests.  Run with:  python -m pytest -q"""
import os
import sys

import chess
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import (SearchConfig, Searcher, RandomPlayer, HeuristicPlayer, EnginePlayer,
                    play_game, evaluate, evaluate_white, MATE)
from engine.search import MATE_BOUND

POSITIONS = [
    chess.STARTING_FEN,
    "r1bqkbnr/pppp1ppp/2n5/4p3/3PP3/5N2/PPP2PPP/RNBQKB1R b KQkq d3 0 3",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",  # "Kiwipete"
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
]


def plain(alpha_beta, ordering=False, depth=3):
    return SearchConfig(alpha_beta=alpha_beta, move_ordering=ordering, quiescence=False,
                        transposition_table=False, iterative_deepening=False, max_depth=depth)


# ---------------------------------------------------------------- evaluation
def test_start_position_is_balanced():
    assert evaluate_white(chess.Board()) == 0


def test_evaluation_is_symmetric():
    """Mirroring the board (and swapping colours) must negate the White-POV score."""
    for fen in POSITIONS:
        b = chess.Board(fen)
        assert evaluate_white(b) == -evaluate_white(b.mirror())


def test_side_to_move_convention():
    b = chess.Board("4k3/8/8/8/8/8/8/3QK3 w - - 0 1")   # White up a queen
    assert evaluate(b) > 800
    b.turn = chess.BLACK
    assert evaluate(b) < -800


# ---------------------------------------------------------------- search
@pytest.mark.parametrize("fen", POSITIONS)
def test_alpha_beta_equals_minimax(fen):
    """Objective 2: alpha-beta returns the same minimax value with fewer nodes."""
    b = chess.Board(fen)
    mm = Searcher(plain(False, depth=3)).search(b)
    ab = Searcher(plain(True, depth=3)).search(b)
    abo = Searcher(plain(True, ordering=True, depth=3)).search(b)
    assert mm.score == ab.score == abo.score
    assert ab.nodes < mm.nodes
    assert abo.nodes <= ab.nodes * 1.05
    # Without ordering, alpha-beta visits moves in the same order as minimax,
    # so it must also pick the very same move.
    assert mm.move == ab.move


def test_board_is_restored_after_search():
    b = chess.Board(POSITIONS[2])
    fen = b.fen()
    Searcher(SearchConfig(max_depth=3)).search(b)
    assert b.fen() == fen
    Searcher(SearchConfig(max_depth=10, time_limit=0.2)).search(b)   # aborted by timeout
    assert b.fen() == fen


@pytest.mark.parametrize("fen,best", [
    ("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "d1d8"),                                  # back-rank mate
    ("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "h5f7"),   # scholar's mate
    ("k7/8/1K6/8/8/8/8/7R w - - 0 1", "h1h8"),
])
def test_finds_mate_in_one(fen, best):
    r = Searcher(SearchConfig(max_depth=3)).search(chess.Board(fen))
    assert r.move.uci() == best
    assert r.score > MATE_BOUND


def test_finds_mate_in_two():
    # Two-rook ladder; Stockfish confirms mate in 2 (1.Rc2 ... 2.R mates)
    b = chess.Board("1k6/8/8/8/8/8/R7/1R5K w - - 0 1")
    r = Searcher(SearchConfig(max_depth=5)).search(b)
    assert r.score > MATE_BOUND and MATE - r.score == 3   # mate on ply 3 = move 2


def test_wins_hanging_queen():
    b = chess.Board("rnb1kbnr/pppp1ppp/8/4p1q1/4P3/3P4/PPP2PPP/RNBQKBNR w KQkq - 1 3")
    r = Searcher(SearchConfig(max_depth=3)).search(b)
    assert r.move == chess.Move.from_uci("c1g5")


def test_quiescence_avoids_horizon_blunder():
    """Rxd5?? wins a pawn at depth 1 but loses the rook to ...exd5 - QS must see it."""
    b = chess.Board("4k3/8/4p3/3p4/8/8/8/3RK3 w - - 0 1")
    no_qs = Searcher(SearchConfig(quiescence=False, iterative_deepening=False, max_depth=1,
                                  transposition_table=False)).search(b)
    qs = Searcher(SearchConfig(quiescence=True, iterative_deepening=False, max_depth=1,
                               transposition_table=False)).search(b)
    assert no_qs.move.uci() == "d1d5"
    assert qs.move.uci() != "d1d5"


def test_time_limit_respected():
    r = Searcher(SearchConfig(max_depth=30, time_limit=0.5)).search(chess.Board(POSITIONS[2]))
    assert r.time < 1.0 and r.depth >= 1 and r.move in chess.Board(POSITIONS[2]).legal_moves


def test_quiescence_requires_alpha_beta():
    with pytest.raises(ValueError):
        Searcher(SearchConfig(alpha_beta=False, quiescence=True))


# ---------------------------------------------------------------- game loop
def test_random_games_complete_legally():
    for seed in range(5):
        g = play_game(RandomPlayer(seed), RandomPlayer(seed + 100))
        assert g.result in ("1-0", "0-1", "1/2-1/2")


def test_engine_beats_random():
    eng = EnginePlayer(SearchConfig(max_depth=2))
    g = play_game(eng, RandomPlayer(1), max_plies=200)
    assert g.result == "1-0"
