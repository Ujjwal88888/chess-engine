"""
Experiment 3 (report Step 5, last bullet): find the Stockfish level at which the
engine scores about 50%.

Stockfish's "Skill Level" (0..20) is swept upward.  Because even Skill 0 can be
too strong for a Python engine, weaker settings are available by also capping
Stockfish's search depth (spec "stockfish:<skill>:<movetime>:<depth>").  The
engine's score against each level is plotted and the 50% crossing is
interpolated.

Usage:
    python experiments/stockfish_calibration.py
    python experiments/stockfish_calibration.py --games 20 --time 1.0 \
        --levels "0:0.05:1,0:0.05:2,0:0.05:3,0:0.05,1:0.05,2:0.05,3:0.05,5:0.05"
"""
import argparse
import os

from common import RESULTS_DIR, SERIES, TEXT2, md_table, run_match, style_axes, write_csv
from engine import find_stockfish

DEFAULT_LEVELS = "0:0.05:1,0:0.05:2,0:0.05:3,0:0.05,1:0.05,2:0.05,4:0.05"


def label(spec):
    p = spec.split(":")
    s = f"Skill {p[0]}"
    if len(p) > 2 and p[2]:
        s += f", depth {p[2]}"
    return s


def interpolate_50(rows):
    pts = [(i, r["score_pct"]) for i, r in enumerate(rows)]
    for (i0, s0), (i1, s1) in zip(pts, pts[1:]):
        if (s0 - 50) * (s1 - 50) <= 0 and s0 != s1:
            frac = (s0 - 50) / (s0 - s1)
            return rows[i0]["level"] if frac < 0.5 else rows[i1]["level"], i0 + frac
    return None, None


def plot(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8.5, 4.2), dpi=150)
    xs = list(range(len(rows)))
    ys = [r["score_pct"] for r in rows]
    ax.axhline(50, color="#999999", linewidth=1, linestyle=(0, (4, 3)))
    ax.text(len(rows) - 1, 52, "50% (equal strength)", ha="right", fontsize=8, color=TEXT2)
    ax.plot(xs, ys, color=SERIES[0], linewidth=2, marker="o", markersize=6,
            markeredgecolor="white", markeredgewidth=1.5)
    for x, y, r in zip(xs, ys, rows):
        ax.annotate(f"{y:.0f}%", (x, y), textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=8, color=TEXT2)
    ax.set_xticks(xs)
    ax.set_xticklabels([r["level"] for r in rows], rotation=20, ha="right", fontsize=8)
    ax.set_ylim(-5, 110)
    style_axes(ax, "Engine score vs Stockfish level", None, "Engine score (%)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--time", type=float, default=0.5, help="seconds per move for our engine")
    ap.add_argument("--levels", default=DEFAULT_LEVELS,
                    help="comma list of skill[:movetime[:depth]]")
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args()
    if not find_stockfish():
        raise SystemExit("Stockfish not found - install it or set STOCKFISH_PATH.")

    rows = []
    for lv in args.levels.split(","):
        spec = f"stockfish:{lv}"
        res = run_match("full", spec, args.games, args.time, workers=args.workers,
                        tag=f"full_vs_{spec}".replace(":", "-").replace(".", "p"))
        res["level"] = label(lv)
        rows.append(res)
        print("  ", res)

    best, pos = interpolate_50(rows)
    write_csv(os.path.join(RESULTS_DIR, "stockfish_calibration.csv"), rows)
    with open(os.path.join(RESULTS_DIR, "stockfish_calibration.md"), "w") as fh:
        fh.write("# Experiment 3 - Stockfish calibration\n\n")
        fh.write(f"{args.games} games per level, colours alternating, engine at {args.time}s/move, "
                 "Stockfish 50 ms/move (plus a depth cap where shown).\n\n")
        fh.write(md_table(rows, ["level", "games", "wins", "draws", "losses", "score_pct", "avg_plies"]))
        if best:
            fh.write(f"\n\n**The engine scores about 50% around: {best}.**\n")
        else:
            fh.write("\n\nThe 50% point lies outside the tested range - widen `--levels`.\n")
        fh.write("\n![calibration](stockfish_calibration.png)\n")
    plot(rows, os.path.join(RESULTS_DIR, "stockfish_calibration.png"))


if __name__ == "__main__":
    main()
