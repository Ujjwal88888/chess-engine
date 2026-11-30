"""
Play against the engine in the terminal (report Step 6 - demo for the examiner).

    python play_cli.py                    # you are White, 2 s per engine move
    python play_cli.py --color black --time 5
    python play_cli.py --watch            # engine vs Stockfish / random, for a demo

Enter moves in SAN (e4, Nf3, O-O, exd5, e8=Q) or UCI (e2e4).
Commands: undo, hint, fen, pgn, resign, quit
"""
import argparse
import sys

import chess
import chess.pgn

from engine import EnginePlayer, RandomPlayer, SearchConfig, StockfishPlayer

GLYPHS = {"P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
          "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚"}


def show(board: chess.Board, flip: bool, unicode: bool = True):
    ranks = range(8) if flip else range(7, -1, -1)
    files = range(7, -1, -1) if flip else range(8)
    last = board.peek() if board.move_stack else None
    print()
    for r in ranks:
        row = f" {r + 1} "
        for f in files:
            sq = chess.square(f, r)
            p = board.piece_at(sq)
            ch = (GLYPHS[p.symbol()] if unicode else p.symbol()) if p else ("·" if unicode else ".")
            mark = "*" if last and sq in (last.from_square, last.to_square) else " "
            row += ch + mark
        print(row)
    print("   " + " ".join("hgfedcba"[i] if flip else "abcdefgh"[i] for i in range(8)) + "\n")


def describe(res):
    pv = " ".join(m.uci() for m in res.pv[:6])
    return (f"[depth {res.depth}, eval {res.score_str()} (engine's view), "
            f"{res.total_nodes:,} nodes, {res.time:.2f}s, {res.nps:,.0f} n/s]  pv: {pv}")


def parse(board, text):
    for parser in (board.parse_san, board.parse_uci):
        try:
            return parser(text)
        except ValueError:
            continue
    return None


def human_game(args):
    engine = EnginePlayer(SearchConfig(max_depth=64, time_limit=args.time))
    board = chess.Board()
    human = chess.WHITE if args.color == "white" else chess.BLACK
    flip = human == chess.BLACK
    print(__doc__)
    while not board.is_game_over(claim_draw=True):
        show(board, flip, not args.ascii)
        if board.turn == human:
            text = input("Your move: ").strip()
            if text in ("quit", "exit"):
                return
            if text == "resign":
                print("You resigned.")
                break
            if text == "fen":
                print(board.fen())
                continue
            if text == "pgn":
                print(chess.pgn.Game.from_board(board))
                continue
            if text == "undo":
                for _ in range(2 if len(board.move_stack) >= 2 else len(board.move_stack)):
                    board.pop()
                continue
            if text == "hint":
                res = engine.searcher.search(board, time_limit=args.time)
                print(f"Hint: {board.san(res.move)}  {describe(res)}")
                continue
            move = parse(board, text)
            if move is None or move not in board.legal_moves:
                print("Illegal or unrecognised move. Legal moves:",
                      ", ".join(board.san(m) for m in board.legal_moves))
                continue
            board.push(move)
        else:
            print("Engine is thinking ...")
            move = engine.choose_move(board)
            san = board.san(move)
            board.push(move)
            print(f"Engine plays {san}   {describe(engine.last_result)}")
    show(board, flip, not args.ascii)
    print("Game over:", board.result(claim_draw=True))
    print(chess.pgn.Game.from_board(board))


def watch_game(args):
    from engine import play_game
    engine = EnginePlayer(SearchConfig(max_depth=64, time_limit=args.time), "Engine")
    opp = (StockfishPlayer(args.skill, 0.05) if args.opponent == "stockfish" else RandomPlayer())
    try:
        rec = play_game(engine, opp, verbose=True)
    finally:
        opp.close()
    print(rec.pgn)


def main():
    ap = argparse.ArgumentParser(description="Play against the alpha-beta chess engine")
    ap.add_argument("--color", choices=["white", "black"], default="white")
    ap.add_argument("--time", type=float, default=2.0, help="engine seconds per move")
    ap.add_argument("--ascii", action="store_true", help="use letters instead of chess glyphs")
    ap.add_argument("--watch", action="store_true", help="watch engine vs an opponent")
    ap.add_argument("--opponent", choices=["stockfish", "random"], default="stockfish")
    ap.add_argument("--skill", type=int, default=0)
    args = ap.parse_args()
    try:
        watch_game(args) if args.watch else human_game(args)
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")
        sys.exit(0)


if __name__ == "__main__":
    main()
