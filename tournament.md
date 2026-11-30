# Experiment 2 - Tournament results of the final engine

Colours alternate and the 50-line opening suite is played with both colours; `time_per_move_s` is the search budget of our engines. Score = (wins + ½·draws)/games. Games reaching 300 plies are adjudicated on material.

| opponent | games | wins | draws | losses | score_pct | avg_plies | time_per_move_s |
|---|---|---|---|---|---|---|---|
| Random | 100 | 100 | 0 | 0 | 100.0 | 27.6 | 0.2 |
| Heuristic | 100 | 100 | 0 | 0 | 100.0 | 30.1 | 0.2 |
| Baseline(material, no QS) | 100 | 93 | 3 | 4 | 94.5 | 94.2 | 0.2 |

![tournament](tournament.png)

PGNs of every game are in `results/games/`.
