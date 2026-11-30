"""
Browser demo: play the engine on a clickable board.

    python web/app.py            then open http://127.0.0.1:5000

The server is stateless: the page sends the list of moves so far, the server
replays them, validates the new move, lets the engine reply and returns the
new position plus the engine's search statistics.
"""
import os
import sys

from flask import Flask, jsonify, request, send_from_directory

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
import chess.pgn  # noqa: E402

from engine import SearchConfig, Searcher  # noqa: E402

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), "static"))
searcher = Searcher(SearchConfig(max_depth=64, time_limit=2.0))


def board_from(moves):
    board = chess.Board()
    for uci in moves:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError(f"illegal move in history: {uci}")
        board.push(move)
    return board


def status(board):
    if board.is_checkmate():
        return ("Checkmate - " + ("Black" if board.turn == chess.WHITE else "White") + " wins")
    if board.is_stalemate():
        return "Draw by stalemate"
    if board.is_insufficient_material():
        return "Draw - insufficient material"
    if board.can_claim_threefold_repetition():
        return "Draw by repetition"
    if board.can_claim_fifty_moves():
        return "Draw by fifty-move rule"
    return ("Check! " if board.is_check() else "") + ("White" if board.turn else "Black") + " to move"


def state(board, info=None):
    sans, b = [], chess.Board()
    for m in board.move_stack:
        sans.append(b.san(m))
        b.push(m)
    return {
        "fen": board.fen(),
        "moves": [m.uci() for m in board.move_stack],
        "san": sans,
        "legal": [m.uci() for m in board.legal_moves],
        "turn": "w" if board.turn else "b",
        "check": board.is_check(),
        "over": board.is_game_over(claim_draw=True),
        "status": status(board),
        "pgn": str(chess.pgn.Game.from_board(board)),
        "engine": info,
    }


def engine_reply(board, think_time):
    res = searcher.search(board, time_limit=think_time)
    san = board.san(res.move)
    board.push(res.move)
    return {
        "move": res.move.uci(), "san": san, "depth": res.depth, "score": res.score_str(),
        "nodes": res.total_nodes, "time": round(res.time, 2), "nps": int(res.nps),
        "pv": [m.uci() for m in res.pv[:8]],
        "iterations": [vars(i) for i in res.iterations],
    }


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/state")
def api_state():
    data = request.get_json(force=True)
    try:
        board = board_from(data.get("moves", []))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(state(board))


@app.post("/api/move")
def api_move():
    """Body: {moves: [...], move: "e2e4" | null, time: seconds}. move=null -> engine moves now."""
    data = request.get_json(force=True)
    think = max(0.1, min(float(data.get("time", 2.0)), 30.0))
    try:
        board = board_from(data.get("moves", []))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    if data.get("move"):
        move = chess.Move.from_uci(data["move"])
        if move not in board.legal_moves:
            return jsonify({"error": "illegal move"}), 400
        board.push(move)
    info = None
    if not board.is_game_over(claim_draw=True):
        info = engine_reply(board, think)
    return jsonify(state(board, info))


@app.post("/api/new")
def api_new():
    searcher.clear()
    return jsonify(state(chess.Board()))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Open http://127.0.0.1:{port} in your browser")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=False)
