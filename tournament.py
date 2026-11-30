"""
Experiment 2 (report Step 5, second bullet + Objectives 3 and 5):

The final engine plays N games (default 100, colours alternating, 50-line opening
suite) against:
    random     - random legal moves
    heuristic  - greedy one-ply material grabber
    baseline   - the previous engine: same search but material-only eval and no quiescence

With --ablation it also plays the two single-feature ablations
    nopst      - final engine minus piece-square tables
    noqs       - final engine minus quiescence search
so the contribution of each component can be measured separately.

Usage:
    python experiments/tournament.py                       # 100 games each, 0.5 s/move
    python experiments/tournament.py --games 20 --time 0.2 # quicker
    python experiments/tournament.py --ablation
"""
import argparse
import os
import time

from common import RESULTS_DIR, SERIES, TEXT2, md_table, run_match, style_axes, write_csv


def plot(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = [r["opponent"] for r in rows]
    w = [100 * r["wins"] / r["games"] for r in rows]
    d = [100 * r["draws"] / r["games"] for r in rows]
    l = [100 * r["losses"] / r["games"] for r in rows]
    fig, ax = plt.subplots(figsize=(8, 0.75 * len(rows) + 1.6), dpi=150)
    y = range(len(rows))
    # Win / draw / loss stacked bar with a 2px white gap between segments
    kw = dict(height=0.55, edgecolor="white", linewidth=2)
    ax.barh(y, w, color=SERIES[0], label="Win", **kw)
    ax.barh(y, d, left=w, color="#b5b5b5", label="Draw", **kw)
    ax.barh(y, l, left=[a + b for a, b in zip(w, d)], color=SERIES[1], label="Loss", **kw)
    for i, r in enumerate(rows):
        ax.text(101, i, f"{r['score_pct']}%  (+{r['wins']} ={r['draws']} -{r['losses']})",
                va="center", fontsize=8.5, color=TEXT2)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 135)
    ax.set_xticks([0, 25, 50, 75, 100])
    style_axes(ax, "Final engine: results by opponent (% of games)")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.4, -0.12))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=100)
    ap.add_argument("--time", type=float, default=0.5, help="seconds per move for our engines")
    ap.add_argument("--opponents", default="random,heuristic,baseline")
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--fresh", action="store_true", help="discard results of earlier runs")
    ap.add_argument("--plot-only", action="store_true", help="redraw the chart from tournament.csv")
    args = ap.parse_args()
    if args.plot_only:
        import csv
        with open(os.path.join(RESULTS_DIR, "tournament.csv")) as fh:
            rows = [dict(r, games=int(r["games"]), wins=int(r["wins"]), draws=int(r["draws"]),
                         losses=int(r["losses"])) for r in csv.DictReader(fh)]
        return plot(rows, os.path.join(RESULTS_DIR, "tournament.png"))

    opponents = args.opponents.split(",")
    if args.ablation:
        opponents += ["nopst", "noqs"]

    rows = []
    for opp in opponents:
        t0 = time.time()
        res = run_match("full", opp, args.games, args.time, workers=args.workers)
        res["time_per_move_s"] = args.time
        res["wall_time_min"] = round((time.time() - t0) / 60, 1)
        rows.append(res)
        print("  ", res)

    # Merge with earlier runs (so opponents can be played in separate sessions);
    # a re-run against the same opponent replaces its old row.  --fresh starts over.
    csv_path = os.path.join(RESULTS_DIR, "tournament.csv")
    if os.path.exists(csv_path) and not args.fresh:
        import csv
        with open(csv_path) as fh:
            old = [r for r in csv.DictReader(fh) if r["spec"] not in {x["spec"] for x in rows}]
        for r in old:
            for k in ("games", "wins", "draws", "losses"):
                r[k] = int(r[k])
        order = ["random", "heuristic", "baseline", "nopst", "noqs"]
        rows = sorted(old + rows, key=lambda r: order.index(r["spec"]) if r["spec"] in order else 99)
    write_csv(csv_path, rows)
    with open(os.path.join(RESULTS_DIR, "tournament.md"), "w") as fh:
        fh.write("# Experiment 2 - Tournament results of the final engine\n\n")
        fh.write("Colours alternate and the 50-line opening suite is played with both colours; "
                 "`time_per_move_s` is the search budget of our engines. Score = "
                 "(wins + ½·draws)/games. Games reaching 300 plies are adjudicated on material.\n\n")
        fh.write(md_table(rows, ["opponent", "games", "wins", "draws", "losses", "score_pct",
                                 "avg_plies", "time_per_move_s"]))
        fh.write("\n\n![tournament](tournament.png)\n\nPGNs of every game are in `results/games/`.\n")
    plot(rows, os.path.join(RESULTS_DIR, "tournament.png"))


if __name__ == "__main__":
    main()
