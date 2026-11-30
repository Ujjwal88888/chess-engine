"""Shared helpers for the experiment scripts: player factory, opening suite, parallel matches, plotting style."""
from __future__ import annotations

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import chess  # noqa: E402

from engine import (SearchConfig, RandomPlayer, HeuristicPlayer, EnginePlayer,  # noqa: E402
                    StockfishPlayer, play_game)

RESULTS_DIR = os.path.join(ROOT, "results")
GAMES_DIR = os.path.join(RESULTS_DIR, "games")
os.makedirs(GAMES_DIR, exist_ok=True)

# ---------------------------------------------------------------- engine configurations
def full_config(time_limit):
    """The final engine: alpha-beta + ordering + TT + iterative deepening + quiescence + PST."""
    return SearchConfig(max_depth=64, time_limit=time_limit)


def baseline_config(time_limit):
    """'Previous engine' from the report: same search, but no PST and no quiescence."""
    return SearchConfig(use_pst=False, quiescence=False, max_depth=64, time_limit=time_limit)


def make_player(spec: str, seed: int = 0, time_limit: float = 0.5):
    """
    spec examples:
        random | heuristic | full | baseline | nopst | noqs
        stockfish:<skill>[:<movetime>[:<depth>]]
    """
    if spec == "random":
        return RandomPlayer(seed)
    if spec == "heuristic":
        return HeuristicPlayer(seed)
    if spec == "full":
        return EnginePlayer(full_config(time_limit), "Engine(full)")
    if spec == "baseline":
        return EnginePlayer(baseline_config(time_limit), "Baseline(material, no QS)")
    if spec == "nopst":
        return EnginePlayer(SearchConfig(use_pst=False, max_depth=64, time_limit=time_limit),
                            "Engine(no PST)")
    if spec == "noqs":
        return EnginePlayer(SearchConfig(quiescence=False, max_depth=64, time_limit=time_limit),
                            "Engine(no QS)")
    if spec.startswith("stockfish"):
        parts = spec.split(":")
        skill = int(parts[1]) if len(parts) > 1 else 0
        movetime = float(parts[2]) if len(parts) > 2 else 0.05
        depth = int(parts[3]) if len(parts) > 3 and parts[3] else None
        p = StockfishPlayer(skill, movetime, depth)
        if depth:
            p.name += f"[depth {depth}]"
        return p
    raise ValueError(f"unknown player spec {spec!r}")


# ---------------------------------------------------------------- opening suite
# 50 short, mainstream opening lines.  Each one is played twice (colours swapped),
# so a 100-game match uses every line once per colour and two deterministic
# engines never replay the same game.
OPENINGS = [
    "e4 e5 Nf3 Nc6 Bb5 a6", "e4 e5 Nf3 Nc6 Bc4 Bc5", "e4 e5 Nf3 Nc6 Bc4 Nf6", "e4 e5 Nf3 Nc6 d4 exd4",
    "e4 e5 Nf3 Nf6", "e4 e5 Nf3 d6", "e4 e5 Nc3 Nf6", "e4 e5 f4 exf4", "e4 e5 Bc4 Nf6",
    "e4 c5 Nf3 d6 d4 cxd4", "e4 c5 Nf3 Nc6 d4 cxd4", "e4 c5 Nf3 e6 d4 cxd4", "e4 c5 Nc3 Nc6",
    "e4 c5 c3 Nf6", "e4 c5 Nf3 g6", "e4 e6 d4 d5 Nc3 Bb4", "e4 e6 d4 d5 Nd2 c5", "e4 e6 d4 d5 e5 c5",
    "e4 c6 d4 d5 Nc3 dxe4", "e4 c6 d4 d5 e5 Bf5", "e4 d5 exd5 Qxd5 Nc3 Qa5", "e4 d6 d4 Nf6 Nc3 g6",
    "e4 g6 d4 Bg7", "e4 Nf6 e5 Nd5", "d4 d5 c4 e6 Nc3 Nf6", "d4 d5 c4 c6 Nf3 Nf6", "d4 d5 c4 dxc4 Nf3 Nf6",
    "d4 d5 Nf3 Nf6 Bf4 e6", "d4 d5 Bf4 Nf6 e3 c5", "d4 Nf6 c4 e6 Nc3 Bb4", "d4 Nf6 c4 e6 Nf3 b6",
    "d4 Nf6 c4 g6 Nc3 Bg7", "d4 Nf6 c4 g6 Nc3 d5", "d4 Nf6 c4 c5 d5 e6", "d4 Nf6 c4 e5 dxe5 Ng4",
    "d4 Nf6 Nf3 g6 g3 Bg7", "d4 f5 g3 Nf6 Bg2 e6", "d4 e6 c4 Bb4+", "d4 d6 e4 Nf6 Nc3 g6",
    "c4 e5 Nc3 Nf6 Nf3 Nc6", "c4 c5 Nc3 Nc6 g3 g6", "c4 Nf6 Nc3 e6 e4 d5", "c4 e6 Nf3 d5 g3 Nf6",
    "Nf3 d5 g3 Nf6 Bg2 e6", "Nf3 Nf6 c4 g6 Nc3 Bg7", "Nf3 c5 c4 Nc6 Nc3 e5", "g3 d5 Bg2 Nf6 Nf3 c6",
    "b3 e5 Bb2 Nc6 e3 d5", "f4 d5 Nf3 Nf6 e3 g6", "e4 e5 d4 exd4 Qxd4 Nc6",
]


def opening_fen(index: int) -> str:
    board = chess.Board()
    for san in OPENINGS[index % len(OPENINGS)].split():
        board.push_san(san)
    return board.fen()


# ---------------------------------------------------------------- parallel match runner
def _play_one(args):
    game_idx, spec_a, spec_b, time_limit, max_plies = args
    a = make_player(spec_a, seed=game_idx, time_limit=time_limit)
    b = make_player(spec_b, seed=10_000 + game_idx, time_limit=time_limit)
    a_is_white = game_idx % 2 == 0
    white, black = (a, b) if a_is_white else (b, a)
    try:
        rec = play_game(white, black, max_plies=max_plies, start_fen=opening_fen(game_idx // 2))
    finally:
        a.close()
        b.close()
    if rec.result == "1/2-1/2":
        score_a = 0.5
    else:
        white_won = rec.result == "1-0"
        score_a = 1.0 if white_won == a_is_white else 0.0
    return game_idx, a_is_white, score_a, asdict(rec)


def run_match(spec_a, spec_b, games, time_limit, max_plies=300, workers=None, tag=None,
              progress=True):
    """Play `games` games A vs B (colours alternate). Returns summary dict; writes PGN."""
    workers = workers or max(1, (os.cpu_count() or 2))
    jobs = [(i, spec_a, spec_b, time_limit, max_plies) for i in range(games)]
    results = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_play_one, j) for j in jobs]
        for n, f in enumerate(as_completed(futures), 1):
            results.append(f.result())
            if progress:
                w = sum(1 for r in results if r[2] == 1.0)
                d = sum(1 for r in results if r[2] == 0.5)
                l = len(results) - w - d
                print(f"\r  {spec_a} vs {spec_b}: {n}/{games}  (+{w} ={d} -{l})", end="", flush=True)
    if progress:
        print()
    results.sort()
    tag = tag or f"{spec_a}_vs_{spec_b}".replace(":", "-")
    with open(os.path.join(GAMES_DIR, f"{tag}.pgn"), "w") as fh:
        for r in results:
            fh.write(r[3]["pgn"] + "\n\n")
    wins = sum(1 for r in results if r[2] == 1.0)
    draws = sum(1 for r in results if r[2] == 0.5)
    losses = len(results) - wins - draws
    name_b = results[0][3]["black"] if results[0][1] else results[0][3]["white"]
    return {
        "opponent": name_b, "spec": spec_b, "games": len(results),
        "wins": wins, "draws": draws, "losses": losses,
        "score_pct": round(100 * (wins + 0.5 * draws) / len(results), 1),
        "avg_plies": round(sum(r[3]["plies"] for r in results) / len(results), 1),
    }


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def md_table(rows, columns=None):
    columns = columns or list(rows[0].keys())
    out = ["| " + " | ".join(columns) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(r[c]) for c in columns) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------- plotting style
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def style_axes(ax, title=None, xlabel=None, ylabel=None):
    import matplotlib.pyplot as plt  # noqa: F401
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=TEXT2, fontsize=10)
    if ylabel:
        ax.set_ylabel(ylabel, color=TEXT2, fontsize=10)
