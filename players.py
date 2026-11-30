"""
Players used in the experiments (report Section 3.2, Steps 1 and 5):

    RandomPlayer      - uniformly random legal move (baseline, Step 1)
    HeuristicPlayer   - greedy 1-ply: best immediate material gain, else random
    EnginePlayer      - our search engine with any SearchConfig
    StockfishPlayer   - Stockfish via UCI at a chosen "Skill Level"
"""
from __future__ import annotations

import os
import random
import shutil
from typing import Optional

import chess
import chess.engine

from .evaluation import evaluate_material
from .search import SearchConfig, Searcher, SearchResult


class Player:
    name = "player"

    def choose_move(self, board: chess.Board) -> chess.Move:
        raise NotImplementedError

    def new_game(self):
        pass

    def close(self):
        pass


class RandomPlayer(Player):
    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.name = "Random"

    def choose_move(self, board):
        return self.rng.choice(list(board.legal_moves))


class HeuristicPlayer(Player):
    """Greedy one-ply player: mate if possible, else maximise material after the move."""

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.name = "Heuristic"

    def choose_move(self, board):
        sign = 1 if board.turn == chess.WHITE else -1
        best, best_moves = None, []
        for move in board.legal_moves:
            board.push(move)
            if board.is_checkmate():
                board.pop()
                return move
            score = sign * evaluate_material(board)
            board.pop()
            if best is None or score > best:
                best, best_moves = score, [move]
            elif score == best:
                best_moves.append(move)
        return self.rng.choice(best_moves)


class EnginePlayer(Player):
    def __init__(self, config: Optional[SearchConfig] = None, name: Optional[str] = None):
        self.config = config or SearchConfig()
        self.searcher = Searcher(self.config)
        self.name = name or self.config.label()
        self.last_result: Optional[SearchResult] = None
        self.history: list[SearchResult] = []

    def new_game(self):
        self.searcher.clear()

    def choose_move(self, board):
        result = self.searcher.search(board)
        self.last_result = result
        self.history.append(result)
        return result.move


def find_stockfish() -> Optional[str]:
    for candidate in (os.environ.get("STOCKFISH_PATH"), shutil.which("stockfish"),
                      "/usr/games/stockfish", "/usr/local/bin/stockfish",
                      "/opt/homebrew/bin/stockfish"):
        if candidate and os.path.exists(candidate):
            return candidate
    return None


class StockfishPlayer(Player):
    """
    Stockfish at a given Skill Level (0 = weakest .. 20 = full strength).
    `movetime` keeps it fast; `depth` can also be capped to weaken it further.
    """

    def __init__(self, skill_level: int = 0, movetime: float = 0.05,
                 depth: Optional[int] = None, path: Optional[str] = None):
        path = path or find_stockfish()
        if not path:
            raise RuntimeError("Stockfish not found. Install it (e.g. `sudo apt install stockfish`, "
                               "`brew install stockfish`, or download from stockfishchess.org) "
                               "or set STOCKFISH_PATH.")
        self.engine = chess.engine.SimpleEngine.popen_uci(path)
        self.engine.configure({"Skill Level": skill_level, "Threads": 1, "Hash": 16})
        self.limit = chess.engine.Limit(time=movetime, depth=depth)
        self.skill_level = skill_level
        self.name = f"Stockfish(skill={skill_level})"

    def new_game(self):
        # Clear Stockfish's hash between games
        self.engine.configure({"Clear Hash": None})

    def choose_move(self, board):
        return self.engine.play(board, self.limit).move

    def close(self):
        try:
            self.engine.quit()
        except Exception:
            pass
