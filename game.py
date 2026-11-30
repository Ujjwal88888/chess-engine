"""Game loop (report Step 1): plays one complete game between two players."""
from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Optional

import chess
import chess.pgn

from .players import Player


@dataclass
class GameRecord:
    white: str
    black: str
    result: str           # "1-0", "0-1", "1/2-1/2"
    termination: str      # checkmate, stalemate, repetition, move limit ...
    plies: int
    pgn: str


def _termination(board: chess.Board, hit_limit: bool) -> str:
    if hit_limit:
        return "move limit (adjudicated)"
    outcome = board.outcome(claim_draw=True)
    return outcome.termination.name.lower().replace("_", " ") if outcome else "unknown"


def adjudicate(board: chess.Board) -> str:
    """At the move limit, give the game to the side ahead by >= 3 pawns of material, else draw."""
    from .evaluation import evaluate_material
    m = evaluate_material(board)
    if m >= 300:
        return "1-0"
    if m <= -300:
        return "0-1"
    return "1/2-1/2"


def play_game(white: Player, black: Player, max_plies: int = 300,
              start_fen: Optional[str] = None, verbose: bool = False) -> GameRecord:
    board = chess.Board(start_fen) if start_fen else chess.Board()
    white.new_game()
    black.new_game()

    hit_limit = False
    while not board.is_game_over(claim_draw=True):
        if len(board.move_stack) >= max_plies:
            hit_limit = True
            break
        player = white if board.turn == chess.WHITE else black
        move = player.choose_move(board)
        if move is None or move not in board.legal_moves:
            raise RuntimeError(f"{player.name} produced illegal move {move} in {board.fen()}")
        if verbose:
            print(f"{len(board.move_stack)//2 + 1}{'.' if board.turn else '...'} {board.san(move)}")
        board.push(move)

    result = adjudicate(board) if hit_limit else board.result(claim_draw=True)

    game = chess.pgn.Game.from_board(board)
    game.headers.update({
        "Event": "AI Application - Chess Engine Experiments",
        "Date": datetime.date.today().strftime("%Y.%m.%d"),
        "White": white.name, "Black": black.name, "Result": result,
        "Termination": _termination(board, hit_limit),
    })
    if start_fen:
        game.headers["FEN"] = start_fen
        game.headers["SetUp"] = "1"
    return GameRecord(white.name, black.name, result, _termination(board, hit_limit),
                      len(board.move_stack), str(game))
