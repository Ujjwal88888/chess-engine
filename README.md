# Chess Engine Using Minimax with Alpha-Beta Pruning

This is the implementation of the project report *"Chess Engine Using Minimax with Alpha-Beta Pruning"* for the AI Application course.

The python-chess library handles the rules: legal moves, check, castling, en passant and draws. The engine supplies the AI part: the evaluation function, the search, and the search optimizations.

## What is implemented (mapped to the report)

| Report item | Where |
|---|---|
| Step 1: baseline, random player, full game loop | `engine/players.py` (`RandomPlayer`), `engine/game.py` |
| Step 2: evaluation (P 100, N 320, B 330, R 500, Q 900 + piece-square tables) | `engine/evaluation.py` |
| Step 3: minimax, then alpha-beta (negamax form, "using max") | `engine/search.py` (`Searcher.negamax`) |
| Step 4: move ordering (TT move, promotions, MVV-LVA captures, killers), iterative deepening with a time limit, quiescence search, optional transposition table | `engine/search.py` |
| Step 5: experiments (nodes and time at depths 2–5; 100-game matches vs random, heuristic and the previous engine; Stockfish calibration) | `experiments/` |
| Step 6: demo where the examiner plays the engine | `web/app.py` (browser), `play_cli.py` (terminal) |

Each technique can be turned on or off through `SearchConfig`: `alpha_beta`, `move_ordering`, `quiescence`, `use_pst`, `transposition_table` and `iterative_deepening`. The experiments compare these configurations.

## Setup

```bash
pip install -r requirements.txt
# Stockfish (only for the Stockfish experiment / watch mode):
#   Ubuntu: sudo apt install stockfish      macOS: brew install stockfish
#   Windows: download from stockfishchess.org and set STOCKFISH_PATH=C:\path\to\stockfish.exe
python -m pytest -q          # 18 correctness tests
```

## Demo (Step 6)

```bash
python web/app.py            # open http://127.0.0.1:5000. Click to move; shows depth, eval, nodes, PV per iteration
python play_cli.py           # terminal version (--color black, --time 5, commands: undo / hint / pgn)
python play_cli.py --watch --opponent stockfish --skill 0     # engine vs Stockfish
```

## Experiments (Step 5)

```bash
python experiments/search_comparison.py                 # Exp 1: minimax vs alpha-beta vs ordering (~15 min)
python experiments/tournament.py --games 100 --time 0.5 # Exp 2: vs random / heuristic / baseline
python experiments/tournament.py --games 50 --opponents nopst,noqs   # ablation: PST alone, quiescence alone
python experiments/stockfish_calibration.py --games 20  # Exp 3: find the Stockfish level with ~50% score
```

Each script writes a CSV, a Markdown table and a PNG chart to `results/`. Every game is saved as a PGN in `results/games/`. Use `--quick` for a fast smoke run of Experiment 1. A larger `--time` makes the engine stronger but slower.

## Results included in `results/` (from a run on a 2-core machine)

**Experiment 1: alpha-beta returns the minimax value with far fewer nodes** (average over 6 positions)

| Depth | Minimax nodes | Alpha-beta | + move ordering | Minimax time | AB + ordering time |
|---|---|---|---|---|---|
| 2 | 1,097 | 388 (35%) | 109 (9.9%) | 0.035 s | 0.005 s |
| 3 | 41,985 | 6,021 (14%) | 1,299 (3.1%) | 1.48 s | 0.044 s |
| 4 | 1,549,246 | 81,812 (5.3%) | 5,159 (0.3%) | 50.7 s | 0.24 s |
| 5 | not run (too slow) | 1,384,810 | 54,364 | — | 2.1 s |

- All variants returned the **same score in every position at every depth** (24 of 24 checks). This shows alpha-beta is exact.
- With ordering, the effective branching factor falls from about 37 (minimax) to about 4–10. Depth 5 takes 2 s with ordering instead of 50 s without it.
- In a fixed 2 s per move, iterative deepening reached an average depth of 4.0 (alpha-beta only), 4.67 (+ ordering) and 4.83 (+ transposition table).
- Without quiescence, the scores swing between odd and even depths (for example, the QGD position gives −225 / +120 / −225 / +115). This is the horizon effect that quiescence search fixes.

**Experiment 2: final engine, 0.2 s per move, 100 games each, colours alternating, 50 opening lines**

| Opponent | W | D | L | Score |
|---|---|---|---|---|
| Random | 100 | 0 | 0 | 100% |
| Heuristic (greedy 1-ply) | 100 | 0 | 0 | 100% |
| Baseline (same search, material only, no quiescence) | 93 | 3 | 4 | 94.5% |

The result against the baseline measures the combined value of the piece-square tables and quiescence search.

**Not yet run (run them with the commands above):** the single-feature ablation (`nopst`, `noqs`) and the Stockfish calibration. In a short smoke test, the engine beat Stockfish Skill 0 capped at depth 1 in 2 of 2 games, so the 50% point should lie in the depth-capped Skill 0 range. The default level sweep in `stockfish_calibration.py` covers that range.

## Project layout

```
engine/            evaluation.py, search.py, players.py, game.py
experiments/       common.py (player factory, opening suite, parallel runner), search_comparison.py,
                   tournament.py, stockfish_calibration.py
web/               app.py + static/index.html  (browser demo)
play_cli.py        terminal demo
tests/             test_engine.py
results/           tables, charts, PGNs
```

## Notes and limitations

- Python reaches about 25k nodes/s, so the engine searches 4–6 plies in 1–2 s. This matches the beginner club level expected in the report's feasibility section.
- Draws by repetition, the fifty-move rule and insufficient material are recognised inside the search.
- Out of scope, as in the report: opening book, endgame tablebases, and neural-network evaluation (future work).
