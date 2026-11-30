# Experiment 1 - Search comparison

Averages over 6 test positions. Fixed-depth runs use the full evaluation (material + PST) and no quiescence, so all variants search the same tree.

## A. Fixed depth

| variant | depth | avg_nodes | nodes_vs_minimax | branching_factor | avg_time_s | max_time_s |
|---|---|---|---|---|---|---|
| Minimax | 2 | 1097 | 100.0% |  | 0.035 | 0.067 |
| Minimax | 3 | 41985 | 100.0% | 38.3 | 1.481 | 3.574 |
| Minimax | 4 | 1549246 | 100.0% | 36.9 | 50.738 | 140.101 |
| Alpha-beta | 2 | 388 | 35.4% |  | 0.014 | 0.038 |
| Alpha-beta | 3 | 6021 | 14.3% | 15.5 | 0.204 | 0.632 |
| Alpha-beta | 4 | 81812 | 5.3% | 13.6 | 2.932 | 12.617 |
| Alpha-beta | 5 | 1384810 | — | 16.9 | 49.888 | 228.116 |
| Alpha-beta + ordering | 2 | 109 | 9.9% |  | 0.005 | 0.008 |
| Alpha-beta + ordering | 3 | 1299 | 3.1% | 11.9 | 0.044 | 0.078 |
| Alpha-beta + ordering | 4 | 5159 | 0.3% | 4.0 | 0.239 | 0.354 |
| Alpha-beta + ordering | 5 | 54364 | — | 10.5 | 2.139 | 3.566 |
| Alpha-beta + ordering + TT + ID | 2 | 145 | 13.2% |  | 0.006 | 0.011 |
| Alpha-beta + ordering + TT + ID | 3 | 1432 | 3.4% | 9.9 | 0.053 | 0.094 |
| Alpha-beta + ordering + TT + ID | 4 | 5367 | 0.3% | 3.7 | 0.247 | 0.446 |
| Alpha-beta + ordering + TT + ID | 5 | 42576 | — | 7.9 | 1.724 | 2.863 |

### Same move/value check (best move and score in centipawns; ≠ marks a different value)

| depth | position | reference | Minimax | Alpha-beta | Alpha-beta + ordering | Alpha-beta + ordering + TT + ID |
|---|---|---|---|---|---|---|
| 2 | Italian game | Minimax | Nc3 (-50) | Nc3 (-50) | Nc3 (-50) | Nc3 (-50) |
| 2 | Kiwipete (tactical) | Minimax | Bxa6 (70) | Bxa6 (70) | Bxa6 (70) | Bxa6 (70) |
| 2 | Queen's Gambit Declined | Minimax | dxc4 (-225) | dxc4 (-225) | dxc4 (-225) | dxc4 (-225) |
| 2 | Rook endgame | Minimax | Rxf4+ (70) | Rxf4+ (70) | Rxf4+ (70) | Rxf4+ (70) |
| 2 | Sicilian middlegame | Minimax | Nxc6 (70) | Nxc6 (70) | Nxc6 (70) | Nxc6 (70) |
| 2 | Start position | Minimax | Nf3 (0) | Nf3 (0) | Nf3 (0) | Nf3 (0) |
| 3 | Italian game | Minimax | Bd5 (135) | Bd5 (135) | Bd5 (135) | Bd5 (135) |
| 3 | Kiwipete (tactical) | Minimax | Bxa6 (400) | Bxa6 (400) | Bxa6 (400) | Bxa6 (400) |
| 3 | Queen's Gambit Declined | Minimax | dxc4 (120) | dxc4 (120) | dxc4 (120) | dxc4 (120) |
| 3 | Rook endgame | Minimax | Rxf4+ (110) | Rxf4+ (110) | Rxf4+ (110) | Rxf4+ (110) |
| 3 | Sicilian middlegame | Minimax | Bb5 (295) | Bb5 (295) | Bb5 (295) | Bb5 (295) |
| 3 | Start position | Minimax | Nf3 (50) | Nf3 (50) | Nf3 (50) | Nf3 (50) |
| 4 | Italian game | Minimax | Bb5 (-70) | Bb5 (-70) | Bb5 (-70) | Bb5 (-70) |
| 4 | Kiwipete (tactical) | Minimax | Bxa6 (50) | Bxa6 (50) | Bxa6 (50) | Bxa6 (50) |
| 4 | Queen's Gambit Declined | Minimax | dxc4 (-225) | dxc4 (-225) | dxc4 (-225) | dxc4 (-225) |
| 4 | Rook endgame | Minimax | Rxf4+ (-20) | Rxf4+ (-20) | Rxf4+ (-20) | Rxf4+ (-20) |
| 4 | Sicilian middlegame | Minimax | Bb5 (50) | Bb5 (50) | Bb5 (50) | Bb5 (50) |
| 4 | Start position | Minimax | Nf3 (0) | Nf3 (0) | Nf3 (0) | Nf3 (0) |
| 5 | Italian game | Alpha-beta | — | Nc3 (130) | Nc3 (130) | Nc3 (130) |
| 5 | Kiwipete (tactical) | Alpha-beta | — | dxe6 (315) | dxe6 (315) | dxe6 (315) |
| 5 | Queen's Gambit Declined | Alpha-beta | — | dxc4 (115) | dxc4 (115) | dxc4 (115) |
| 5 | Rook endgame | Alpha-beta | — | Rxf4+ (90) | Rxf4+ (90) | Rxf4+ (90) |
| 5 | Sicilian middlegame | Alpha-beta | — | Bb5 (245) | Bb5 (245) | Bb5 (245) |
| 5 | Start position | Alpha-beta | — | e4 (70) | e4 (70) | e4 (70) |

Rows with a value mismatch: none.

## B. Depth reached within the time limit (iterative deepening)

| configuration | time_limit_s | avg_depth | min_depth | max_depth | avg_nodes |
|---|---|---|---|---|---|
| Alpha-beta (ID only) | 2.0 | 4 | 3 | 5 | 46732 |
| + move ordering | 2.0 | 4.67 | 4 | 6 | 45706 |
| + transposition table | 2.0 | 4.83 | 4 | 7 | 46890 |
| + quiescence (final engine) | 2.0 | 4.83 | 4 | 7 | 69568 |

![nodes and time](search_nodes_time.png)

![depth](depth_within_time.png)
