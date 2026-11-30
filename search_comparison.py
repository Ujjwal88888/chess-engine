"""
Experiment 1 (report Step 5, first bullet + Objective 2/4):

  A. Fixed-depth search, depths 2..5:
       Minimax  vs  Alpha-beta  vs  Alpha-beta + move ordering  vs  + TT/iterative deepening
     -> nodes searched, time per move, and a check that every variant returns the
        same minimax value (alpha-beta is exact, it only skips irrelevant branches).

  B. Time-limited search (iterative deepening): how deep does each configuration get
     in the same time budget?

Usage:
    python experiments/search_comparison.py                 # default (minimax up to depth 4)
    python experiments/search_comparison.py --quick         # fast smoke run
    python experiments/search_comparison.py --minimax-max-depth 5   # very slow in Python
"""
import argparse
import os
import statistics

from common import RESULTS_DIR, SERIES, TEXT2, md_table, style_axes, write_csv

import chess
from engine import SearchConfig, Searcher

POSITIONS = {
    "Start position": chess.STARTING_FEN,
    "Italian game": "r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
    "Queen's Gambit Declined": "rnbqkb1r/ppp2ppp/4pn2/3p2B1/2PP4/2N5/PP2PPPP/R2QKBNR b KQkq - 3 4",
    "Sicilian middlegame": "r1bqkb1r/pp2pppp/2np1n2/8/3NP3/2N5/PPP2PPP/R1BQKB1R w KQkq - 2 6",
    "Kiwipete (tactical)": "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "Rook endgame": "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
}


def fixed(alpha_beta, ordering=False, tt=False, depth=3):
    return SearchConfig(alpha_beta=alpha_beta, move_ordering=ordering, quiescence=False,
                        transposition_table=tt, iterative_deepening=tt, max_depth=depth,
                        time_limit=None)


FIXED_VARIANTS = [
    ("Minimax", dict(alpha_beta=False)),
    ("Alpha-beta", dict(alpha_beta=True)),
    ("Alpha-beta + ordering", dict(alpha_beta=True, ordering=True)),
    ("Alpha-beta + ordering + TT + ID", dict(alpha_beta=True, ordering=True, tt=True)),
]

TIMED_VARIANTS = [
    ("Alpha-beta (ID only)", SearchConfig(move_ordering=False, transposition_table=False, quiescence=False)),
    ("+ move ordering", SearchConfig(transposition_table=False, quiescence=False)),
    ("+ transposition table", SearchConfig(quiescence=False)),
    ("+ quiescence (final engine)", SearchConfig()),
]


def part_a(depths, minimax_max_depth):
    rows, raw = [], []
    for name, kw in FIXED_VARIANTS:
        for d in depths:
            if name == "Minimax" and d > minimax_max_depth:
                continue
            nodes, times = [], []
            for pos_name, fen in POSITIONS.items():
                board = chess.Board(fen)
                r = Searcher(fixed(depth=d, **kw)).search(board)
                nodes.append(r.total_nodes)
                times.append(r.time)
                raw.append({"variant": name, "depth": d, "position": pos_name,
                            "move": board.san(r.move), "score_cp": r.score,
                            "nodes": r.total_nodes, "time_s": round(r.time, 4)})
                print(f"  {name:34s} d={d} {pos_name:24s} {board.san(r.move):7s} "
                      f"score={r.score:6d} nodes={r.total_nodes:9d} t={r.time:7.2f}s")
            rows.append({"variant": name, "depth": d,
                         "avg_nodes": int(statistics.mean(nodes)),
                         "avg_time_s": round(statistics.mean(times), 3),
                         "max_time_s": round(max(times), 3)})
    return rows, raw


def agreement(raw):
    """For each (position, depth), do all variants return the same value?"""
    out = []
    keys = sorted({(r["position"], r["depth"]) for r in raw}, key=lambda k: (k[1], k[0]))
    for pos, d in keys:
        group = {r["variant"]: r for r in raw if r["position"] == pos and r["depth"] == d}
        ref = group.get("Minimax") or group["Alpha-beta"]
        row = {"depth": d, "position": pos, "reference": "Minimax" if "Minimax" in group else "Alpha-beta"}
        for name, _ in FIXED_VARIANTS:
            if name in group:
                g = group[name]
                row[name] = f"{g['move']} ({g['score_cp']})" + ("" if g["score_cp"] == ref["score_cp"] else " ≠")
            else:
                row[name] = "—"
        out.append(row)
    return out


def part_b(time_limit):
    rows = []
    for name, cfg in TIMED_VARIANTS:
        cfg.max_depth, cfg.time_limit = 64, time_limit
        depths, nodes = [], []
        for pos_name, fen in POSITIONS.items():
            r = Searcher(cfg).search(chess.Board(fen))
            depths.append(r.depth)
            nodes.append(r.total_nodes)
            print(f"  {name:30s} {pos_name:24s} depth={r.depth} nodes={r.total_nodes} t={r.time:.2f}s")
        rows.append({"configuration": name, "time_limit_s": time_limit,
                     "avg_depth": round(statistics.mean(depths), 2),
                     "min_depth": min(depths), "max_depth": max(depths),
                     "avg_nodes": int(statistics.mean(nodes))})
    return rows


def plot(rows_a, rows_b, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), dpi=150)
    for metric, ax, ylabel, title in (
            ("avg_nodes", axes[0], "Nodes searched (log scale)", "Nodes searched per move"),
            ("avg_time_s", axes[1], "Seconds per move (log scale)", "Time per move")):
        for i, (name, _) in enumerate(FIXED_VARIANTS):
            pts = [(r["depth"], r[metric]) for r in rows_a if r["variant"] == name]
            if not pts:
                continue
            xs, ys = zip(*pts)
            ax.plot(xs, ys, color=SERIES[i], linewidth=2, marker="o", markersize=5,
                    markeredgecolor="white", markeredgewidth=1.5, label=name)
            ax.annotate(f"{ys[-1]:,.0f}" if metric == "avg_nodes" else f"{ys[-1]:.2f}s",
                        (xs[-1], ys[-1]), textcoords="offset points", xytext=(6, {2: 7, 3: -7}.get(i, 0)),
                        fontsize=8, color=TEXT2, va="center")
        ax.set_yscale("log")
        ax.set_xticks(sorted({r["depth"] for r in rows_a}))
        style_axes(ax, title, "Search depth (plies)", ylabel)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "search_nodes_time.png"))
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4), dpi=150)
    names = [r["configuration"] for r in rows_b]
    vals = [r["avg_depth"] for r in rows_b]
    bars = ax.barh(names, vals, color=SERIES[0], height=0.55, edgecolor="white", linewidth=2)
    for b, v in zip(bars, vals):
        ax.text(v + 0.05, b.get_y() + b.get_height() / 2, f"{v:.2f}", va="center", fontsize=9, color=TEXT2)
    ax.invert_yaxis()
    style_axes(ax, f"Average depth reached in {rows_b[0]['time_limit_s']}s per move", "Plies")
    ax.grid(axis="x", color="#e6e6e6")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "depth_within_time.png"))
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depths", default="2,3,4,5")
    ap.add_argument("--minimax-max-depth", type=int, default=4)
    ap.add_argument("--time-limit", type=float, default=2.0)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--plot-only", action="store_true", help="redraw plots from saved CSVs")
    args = ap.parse_args()
    if args.plot_only:
        import csv
        with open(os.path.join(RESULTS_DIR, "search_fixed_depth.csv")) as fh:
            ra = [dict(r, depth=int(r["depth"]), avg_nodes=int(r["avg_nodes"]),
                       avg_time_s=float(r["avg_time_s"])) for r in csv.DictReader(fh)]
        with open(os.path.join(RESULTS_DIR, "search_time_limited.csv")) as fh:
            rb = [dict(r, avg_depth=float(r["avg_depth"])) for r in csv.DictReader(fh)]
        plot(ra, rb, RESULTS_DIR)
        return
    depths = [int(x) for x in args.depths.split(",")]
    mm_max = args.minimax_max_depth
    if args.quick:
        depths, mm_max, args.time_limit = [2, 3], 3, 0.5

    print("Part A: fixed-depth comparison")
    rows_a, raw = part_a(depths, mm_max)
    # effective branching factor
    for r in rows_a:
        prev = next((p for p in rows_a if p["variant"] == r["variant"] and p["depth"] == r["depth"] - 1), None)
        r["branching_factor"] = round(r["avg_nodes"] / prev["avg_nodes"], 1) if prev else ""
    for r in rows_a:
        mm = next((p for p in rows_a if p["variant"] == "Minimax" and p["depth"] == r["depth"]), None)
        r["nodes_vs_minimax"] = f"{100 * r['avg_nodes'] / mm['avg_nodes']:.1f}%" if mm else "—"
    agree = agreement(raw)

    print("Part B: depth reached within a time limit")
    rows_b = part_b(args.time_limit)

    write_csv(os.path.join(RESULTS_DIR, "search_fixed_depth.csv"), rows_a)
    write_csv(os.path.join(RESULTS_DIR, "search_fixed_depth_raw.csv"), raw)
    write_csv(os.path.join(RESULTS_DIR, "search_time_limited.csv"), rows_b)
    n_disagree = sum(1 for r in agree if any("≠" in str(v) for v in r.values()))
    with open(os.path.join(RESULTS_DIR, "search_comparison.md"), "w") as fh:
        fh.write("# Experiment 1 - Search comparison\n\n")
        fh.write(f"Averages over {len(POSITIONS)} test positions. Fixed-depth runs use the full "
                 "evaluation (material + PST) and no quiescence, so all variants search the "
                 "same tree.\n\n## A. Fixed depth\n\n")
        fh.write(md_table(rows_a, ["variant", "depth", "avg_nodes", "nodes_vs_minimax",
                                   "branching_factor", "avg_time_s", "max_time_s"]))
        fh.write("\n\n### Same move/value check (best move and score in centipawns; ≠ marks a different value)\n\n")
        fh.write(md_table(agree))
        fh.write(f"\n\nRows with a value mismatch: {'none' if n_disagree == 0 else n_disagree}.\n")
        fh.write("\n## B. Depth reached within the time limit (iterative deepening)\n\n")
        fh.write(md_table(rows_b))
        fh.write("\n\n![nodes and time](search_nodes_time.png)\n\n![depth](depth_within_time.png)\n")
    plot(rows_a, rows_b, RESULTS_DIR)
    print(f"Wrote results to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
