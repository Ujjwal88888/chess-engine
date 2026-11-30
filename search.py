"""
Adversarial search (report Sections 3.2 Steps 3-4 and Section 4).

Everything is written in *negamax* form: because chess is zero-sum,
    max_value(position) == -min_value(position for the opponent),
so a single "max" routine handles both players.  This is the "taking
advantage of max to keep the code concise" idea from the report.

The Searcher can be switched between the configurations studied in the
experiments by flags in SearchConfig:

    alpha_beta            plain minimax  vs  alpha-beta pruning
    move_ordering         natural order  vs  TT-move / promotions / MVV-LVA / killers
    quiescence            stop at depth  vs  keep searching captures until quiet
    use_pst               material only  vs  material + piece-square tables
    transposition_table   optional TT (report: "optional optimization")
    iterative_deepening   fixed depth    vs  depth 1, 2, 3 ... until time runs out
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

import chess

from .evaluation import PIECE_VALUES, evaluate, is_endgame

INF = 10_000_000
MATE = 1_000_000          # mate score; a mate found at ply p scores MATE - p
MATE_BOUND = MATE - 1000  # anything above this is a mate score

# Transposition-table bound flags
EXACT, LOWER, UPPER = 0, 1, 2


class SearchTimeout(Exception):
    """Raised inside the search when the time budget for this move is spent."""


@dataclass
class SearchConfig:
    alpha_beta: bool = True
    move_ordering: bool = True
    quiescence: bool = True
    use_pst: bool = True
    transposition_table: bool = True
    iterative_deepening: bool = True
    max_depth: int = 4              # depth for fixed-depth search / cap for iterative deepening
    time_limit: Optional[float] = None  # seconds per move (used with iterative deepening)

    def label(self) -> str:
        parts = ["AlphaBeta" if self.alpha_beta else "Minimax"]
        if self.move_ordering:
            parts.append("Ord")
        if self.quiescence:
            parts.append("QS")
        if self.use_pst:
            parts.append("PST")
        if self.transposition_table:
            parts.append("TT")
        if self.iterative_deepening:
            parts.append("ID")
        return "+".join(parts)


@dataclass
class DepthInfo:
    depth: int
    move: str
    score: int
    nodes: int
    time: float


@dataclass
class SearchResult:
    move: Optional[chess.Move]
    score: int                 # centipawns, side-to-move point of view
    depth: int                 # deepest fully completed depth
    nodes: int                 # main-search nodes
    qnodes: int                # quiescence nodes
    time: float                # seconds
    pv: list = field(default_factory=list)
    iterations: list = field(default_factory=list)

    @property
    def total_nodes(self) -> int:
        return self.nodes + self.qnodes

    @property
    def nps(self) -> float:
        return self.total_nodes / self.time if self.time > 0 else 0.0

    def score_str(self) -> str:
        if abs(self.score) > MATE_BOUND:
            plies = MATE - abs(self.score)
            moves = (plies + 1) // 2
            return f"#{moves}" if self.score > 0 else f"#-{moves}"
        return f"{self.score / 100:+.2f}"


class Searcher:
    def __init__(self, config: Optional[SearchConfig] = None):
        self.config = config or SearchConfig()
        if self.config.quiescence and not self.config.alpha_beta:
            # Quiescence without pruning explodes combinatorially; the report
            # only uses quiescence together with alpha-beta.
            raise ValueError("Quiescence search requires alpha-beta pruning.")
        self.tt: dict = {}
        self.reset_stats()

    # ------------------------------------------------------------------ utils
    def reset_stats(self):
        self.nodes = 0
        self.qnodes = 0
        self.deadline: Optional[float] = None
        self.killers: dict[int, list] = {}

    def clear(self):
        """Forget everything learned (TT) - call between games."""
        self.tt.clear()

    def _check_time(self):
        if self.deadline is not None and ((self.nodes + self.qnodes) & 1023) == 0:
            if time.perf_counter() > self.deadline:
                raise SearchTimeout

    def _evaluate(self, board: chess.Board) -> int:
        return evaluate(board, self.config.use_pst)

    # ---------------------------------------------------------- move ordering
    @staticmethod
    def _victim_value(board: chess.Board, move: chess.Move) -> int:
        if board.is_en_passant(move):
            return PIECE_VALUES[chess.PAWN]
        victim = board.piece_type_at(move.to_square)
        return PIECE_VALUES[victim] if victim else 0

    def _order_moves(self, board: chess.Board, moves, ply: int, tt_move=None):
        """Sort moves best-first: TT/PV move, promotions, captures by MVV-LVA, killers, rest."""
        if not self.config.move_ordering:
            return moves
        killers = self.killers.get(ply, ())

        def key(move: chess.Move) -> int:
            if move == tt_move:
                return 10_000_000
            s = 0
            if move.promotion:
                s += 900_000 + PIECE_VALUES[move.promotion]
            if board.is_capture(move):
                # Most Valuable Victim first, Least Valuable Attacker as tie-break
                attacker = board.piece_type_at(move.from_square)
                s += 100_000 + 10 * self._victim_value(board, move) - PIECE_VALUES[attacker] // 10
            elif move in killers:
                s += 50_000
            return s

        return sorted(moves, key=key, reverse=True)

    def _store_killer(self, move: chess.Move, board: chess.Board, ply: int):
        if board.is_capture(move) or move.promotion:
            return
        k = self.killers.setdefault(ply, [])
        if move not in k:
            k.insert(0, move)
            del k[2:]

    # ----------------------------------------------------- transposition table
    @staticmethod
    def _key(board: chess.Board):
        # python-chess' position key (pieces, side to move, castling, ep square).
        return board._transposition_key()

    @staticmethod
    def _to_tt(score: int, ply: int) -> int:
        if score > MATE_BOUND:
            return score + ply
        if score < -MATE_BOUND:
            return score - ply
        return score

    @staticmethod
    def _from_tt(score: int, ply: int) -> int:
        if score > MATE_BOUND:
            return score - ply
        if score < -MATE_BOUND:
            return score + ply
        return score

    # ------------------------------------------------------------ quiescence
    def quiesce(self, board: chess.Board, alpha: int, beta: int, ply: int) -> int:
        """Search captures only until the position is quiet (fixes the horizon effect)."""
        self.qnodes += 1
        self._check_time()

        in_check = board.is_check()
        if in_check:
            # In check, "standing pat" is illegal: look at every evasion.
            moves = list(board.legal_moves)
            if not moves:
                return -MATE + ply
            best = -INF
        else:
            stand_pat = self._evaluate(board)
            if stand_pat >= beta:
                return stand_pat
            if stand_pat > alpha:
                alpha = stand_pat
            best = stand_pat
            moves = list(board.generate_legal_captures())
            endgame = is_endgame(board)

        for move in self._order_moves(board, moves, ply):
            if not in_check and not endgame and not move.promotion:
                # Delta pruning: even winning this piece (plus a margin) can't raise alpha.
                if best + self._victim_value(board, move) + 200 < alpha:
                    continue
            board.push(move)
            score = -self.quiesce(board, -beta, -alpha, ply + 1)
            board.pop()
            if score > best:
                best = score
            if score > alpha:
                alpha = score
            if alpha >= beta:
                break
        return best

    # ------------------------------------------------------- main (negamax)
    def negamax(self, board: chess.Board, depth: int, alpha: int, beta: int, ply: int) -> int:
        """
        Returns the value of `board` for the side to move, searched `depth` plies.
        With alpha_beta=False this is textbook minimax (alpha/beta are ignored).
        """
        self.nodes += 1
        self._check_time()
        cfg = self.config

        # Draws by rule (not at the root - the root must return a move)
        if ply > 0 and (board.halfmove_clock >= 100 or board.is_repetition(2)
                        or board.is_insufficient_material()):
            return 0

        # Transposition-table probe
        tt_move = None
        key = None
        if cfg.transposition_table:
            key = self._key(board)
            entry = self.tt.get(key)
            if entry is not None:
                e_depth, e_score, e_flag, e_move = entry
                tt_move = e_move
                if ply > 0 and e_depth >= depth:
                    s = self._from_tt(e_score, ply)
                    if e_flag == EXACT:
                        return s
                    if cfg.alpha_beta:
                        if e_flag == LOWER and s >= beta:
                            return s
                        if e_flag == UPPER and s <= alpha:
                            return s

        # Horizon reached
        if depth <= 0:
            if cfg.quiescence:
                return self.quiesce(board, alpha, beta, ply)
            if board.is_check() and not any(board.legal_moves):
                return -MATE + ply
            return self._evaluate(board)

        moves = list(board.legal_moves)
        if not moves:
            return -MATE + ply if board.is_check() else 0  # checkmate / stalemate

        alpha_orig = alpha
        best_score = -INF
        best_move = None
        for move in self._order_moves(board, moves, ply, tt_move):
            board.push(move)
            score = -self.negamax(board, depth - 1, -beta, -alpha, ply + 1)
            board.pop()

            if score > best_score:
                best_score, best_move = score, move
            if cfg.alpha_beta:
                if score > alpha:
                    alpha = score
                if alpha >= beta:          # beta cut-off: opponent won't allow this line
                    self._store_killer(move, board, ply)
                    break

        if cfg.transposition_table:
            if not cfg.alpha_beta:
                flag = EXACT
            elif best_score <= alpha_orig:
                flag = UPPER
            elif best_score >= beta:
                flag = LOWER
            else:
                flag = EXACT
            self.tt[key] = (depth, self._to_tt(best_score, ply), flag, best_move)
        return best_score

    # ------------------------------------------------------------------ root
    def _search_root(self, board: chess.Board, depth: int, pv_move=None):
        cfg = self.config
        moves = list(board.legal_moves)
        tt_move = pv_move
        if tt_move is None and cfg.transposition_table:
            entry = self.tt.get(self._key(board))
            if entry:
                tt_move = entry[3]
        alpha, beta = -INF, INF
        best_move, best_score = None, -INF
        for move in self._order_moves(board, moves, 0, tt_move):
            board.push(move)
            score = -self.negamax(board, depth - 1, -beta, -alpha, 1)
            board.pop()
            if score > best_score:
                best_score, best_move = score, move
            if cfg.alpha_beta and score > alpha:
                alpha = score
        if cfg.transposition_table:
            self.tt[self._key(board)] = (depth, best_score, EXACT, best_move)
        return best_move, best_score

    def _extract_pv(self, board: chess.Board, first_move, max_len: int):
        pv = [first_move]
        if not self.config.transposition_table:
            return pv
        b = board.copy(stack=False)
        b.push(first_move)
        seen = set()
        while len(pv) < max_len:
            entry = self.tt.get(self._key(b))
            if not entry or entry[3] is None or entry[3] not in b.legal_moves:
                break
            k = self._key(b)
            if k in seen:
                break
            seen.add(k)
            pv.append(entry[3])
            b.push(entry[3])
        return pv

    def search(self, board: chess.Board, depth: Optional[int] = None,
               time_limit: Optional[float] = None) -> SearchResult:
        """Pick a move for the side to move. Board is restored on return."""
        cfg = self.config
        depth = depth or cfg.max_depth
        time_limit = time_limit if time_limit is not None else cfg.time_limit
        self.reset_stats()
        start = time.perf_counter()

        legal = list(board.legal_moves)
        if not legal:
            return SearchResult(None, 0, 0, 0, 0, 0.0)

        if not cfg.iterative_deepening:
            move, score = self._search_root(board, depth)
            elapsed = time.perf_counter() - start
            return SearchResult(move, score, depth, self.nodes, self.qnodes, elapsed,
                                self._extract_pv(board, move, depth),
                                [DepthInfo(depth, move.uci(), score, self.nodes + self.qnodes, elapsed)])

        # Iterative deepening: depth 1, 2, 3 ... ; always keep the last completed result.
        if time_limit:
            self.deadline = start + time_limit
        best_move, best_score, done_depth = legal[0], 0, 0
        iterations = []
        stack_len = len(board.move_stack)
        for d in range(1, depth + 1):
            try:
                move, score = self._search_root(board, d, best_move if done_depth else None)
            except SearchTimeout:
                while len(board.move_stack) > stack_len:   # undo moves made inside the aborted search
                    board.pop()
                break
            best_move, best_score, done_depth = move, score, d
            iterations.append(DepthInfo(d, move.uci(), score, self.nodes + self.qnodes,
                                        time.perf_counter() - start))
            if abs(score) > MATE_BOUND:
                break  # forced mate found - deeper search is pointless
            if time_limit:
                # Each new depth costs several times the previous one; don't start
                # an iteration we almost certainly can't finish.
                elapsed = time.perf_counter() - start
                if elapsed > 0.5 * time_limit:
                    break

        elapsed = time.perf_counter() - start
        return SearchResult(best_move, best_score, done_depth, self.nodes, self.qnodes, elapsed,
                            self._extract_pv(board, best_move, max(done_depth, 1)), iterations)
