from __future__ import annotations

from dataclasses import dataclass

import chess
import chess.engine
import chess.pgn

from app.config import settings
from app.models.schemas import (
    GameSummary,
    MistakeCategory,
    MoveHighlight,
    MoveHighlightCategory,
    MoveIssue,
)
from app.services.pgn_parser import parse_pgn_game

# Centipawn-loss thresholds (common chess-site conventions).
INACCURACY_CP = 50
MISTAKE_CP = 100
BLUNDER_CP = 200

MATE_CP = 10_000

# Positions above/below these cp values are treated as clearly winning/losing.
WINNING_CP = 150
LOSING_CP = -150

# When still winning (or still losing), cap how much a single move can hurt metrics.
MAX_WITHIN_WINNING_LOSS = 80
MAX_WITHIN_LOSING_LOSS = 80

# Softer penalty per ply when both lines are winning forced mates for the player.
MATE_PLY_DRIFT_CP = 12

# Stockfish sometimes reports a huge eval instead of an explicit mate score.
MATE_LIKE_CP = 9_900
MISSED_MATE_FAIL_CP = 5

# "Spectacular" is intentionally rare: an engine-approved sacrifice from a
# non-winning position that still leaves the player objectively safe.
SPECTACULAR_MAX_CP_LOSS = 20
SPECTACULAR_MIN_SACRIFICE_CP = 300
SPECTACULAR_MAX_EVAL_BEFORE_CP = 300
SPECTACULAR_MIN_EVAL_AFTER_CP = -50

# For unfinished PGNs, infer the practical result from the final evaluation.
UNFINISHED_WIN_CP = 200
UNFINISHED_LOSS_CP = -200

PIECE_VALUES_CP = {
    chess.PAWN: 100,
    chess.KNIGHT: 300,
    chess.BISHOP: 300,
    chess.ROOK: 500,
    chess.QUEEN: 900,
}


@dataclass(frozen=True)
class EvalSnapshot:
    """Engine evaluation from the player's perspective."""

    cp: int
    mate: int | None  # >0 player delivers mate in N; <0 player gets mated in N


def _chess_color(player_color: str) -> chess.Color:
    return chess.WHITE if player_color == "white" else chess.BLACK


def _score_for_player(pov: chess.engine.PovScore, player: chess.Color) -> chess.engine.Score:
    return pov.white() if player == chess.WHITE else pov.black()


def _snapshot_from_score(score: chess.engine.Score) -> EvalSnapshot:
    mate = score.mate() if score.is_mate() else None
    cp = score.score(mate_score=MATE_CP)
    return EvalSnapshot(cp=int(cp) if cp is not None else 0, mate=mate)


def _snapshot_before_move(info: chess.engine.InfoDict, player_color: str) -> EvalSnapshot:
    player = _chess_color(player_color)
    return _snapshot_from_score(_score_for_player(info["score"], player))


def _snapshot_after_move(
    board: chess.Board,
    engine: chess.engine.SimpleEngine,
    depth: int,
    player_color: str,
) -> EvalSnapshot:
    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    player = _chess_color(player_color)
    return _snapshot_from_score(_score_for_player(info["score"], player))


def _outcome(snapshot: EvalSnapshot) -> str:
    if snapshot.mate is not None:
        if snapshot.mate > 0:
            return "winning"
        if snapshot.mate < 0:
            return "losing"
    if snapshot.cp >= WINNING_CP:
        return "winning"
    if snapshot.cp <= LOSING_CP:
        return "losing"
    return "equal"


def _effective_centipawn_loss(best: EvalSnapshot, played: EvalSnapshot) -> int:
    """
    Centipawn loss used for classification and profile averages.

    Full penalty when a move crosses from a winning position to equal/losing.
    Reduced penalty when the player remains clearly winning (e.g. mate-in-4 → mate-in-6).
    """
    best_outcome = _outcome(best)
    played_outcome = _outcome(played)
    raw_loss = best.cp - played.cp

    if best_outcome == "winning" and played_outcome == "winning":
        if (
            best.mate is not None
            and played.mate is not None
            and best.mate > 0
            and played.mate > 0
        ):
            # Longer mate only (e.g. M6 → M8); faster mate (M6 → M4) costs nothing.
            mate_slippage = max(0, played.mate - best.mate)
            return min(mate_slippage * MATE_PLY_DRIFT_CP, MAX_WITHIN_WINNING_LOSS)
        return max(0, min(raw_loss, MAX_WITHIN_WINNING_LOSS))

    if best_outcome == "losing" and played_outcome == "losing":
        if (
            best.mate is not None
            and played.mate is not None
            and best.mate < 0
            and played.mate < 0
        ):
            mate_slippage = max(0, best.mate - played.mate)
            return min(mate_slippage * MATE_PLY_DRIFT_CP, MAX_WITHIN_LOSING_LOSS)
        return max(0, min(raw_loss, MAX_WITHIN_LOSING_LOSS))

    if best_outcome == "winning" and played_outcome != "winning":
        return max(0, raw_loss)

    return max(0, raw_loss)


def _classify_loss(cp_loss: int) -> MistakeCategory | None:
    if cp_loss >= BLUNDER_CP:
        return MistakeCategory.BLUNDER
    if cp_loss >= MISTAKE_CP:
        return MistakeCategory.MISTAKE
    if cp_loss >= INACCURACY_CP:
        return MistakeCategory.INACCURACY
    return None


def _best_is_mate_like(best: EvalSnapshot) -> bool:
    return (best.mate is not None and best.mate > 0) or best.cp >= MATE_LIKE_CP


def _missed_mate_note(best: EvalSnapshot, played: EvalSnapshot) -> str | None:
    if not _best_is_mate_like(best):
        return None
    if played.cp > MISSED_MATE_FAIL_CP:
        return None
    return "You had mate on the board, but this move turned it into a losing position."


def _mate_like_centipawn_loss(best: EvalSnapshot, played: EvalSnapshot) -> int | None:
    if not _best_is_mate_like(best):
        return None
    if played.cp > MISSED_MATE_FAIL_CP:
        return min(max(0, best.cp - played.cp), MAX_WITHIN_WINNING_LOSS)
    return None


def _color_name(board: chess.Board) -> str:
    return "white" if board.turn == chess.WHITE else "black"


def _full_move_number(ply: int) -> int:
    return (ply + 1) // 2


def _result_for_player_outcome(player_color: str, outcome: str) -> str:
    if outcome == "draw":
        return "1/2-1/2"
    player_is_white = player_color == "white"
    player_wins = outcome == "win"
    if player_wins:
        return "1-0" if player_is_white else "0-1"
    return "0-1" if player_is_white else "1-0"


def _infer_unfinished_result(player_color: str, final_eval: EvalSnapshot) -> str:
    if final_eval.mate is not None and final_eval.mate > 0:
        return _result_for_player_outcome(player_color, "win")
    if final_eval.mate is not None and final_eval.mate < 0:
        return _result_for_player_outcome(player_color, "loss")
    if final_eval.cp >= UNFINISHED_WIN_CP:
        return _result_for_player_outcome(player_color, "win")
    if final_eval.cp <= UNFINISHED_LOSS_CP:
        return _result_for_player_outcome(player_color, "loss")
    return _result_for_player_outcome(player_color, "draw")


def _known_board_result(board: chess.Board) -> str | None:
    outcome = board.outcome(claim_draw=True)
    if outcome is None:
        return None
    return outcome.result()


def _should_infer_result(summary: GameSummary) -> bool:
    return not summary.result or summary.result == "*"


def _final_board(game: chess.pgn.Game) -> chess.Board:
    board = game.board()
    for move in game.mainline_moves():
        board.push(move)
    return board


def infer_unfinished_game_result(pgn_text: str, player_color: str) -> str:
    game, summary = parse_pgn_game(pgn_text)
    if not _should_infer_result(summary):
        return summary.result

    board = _final_board(game)
    known_result = _known_board_result(board)
    if known_result is not None and known_result != "*":
        return known_result

    depth = settings.stockfish_depth
    with chess.engine.SimpleEngine.popen_uci(settings.stockfish_path) as engine:
        final_eval = _snapshot_after_move(board, engine, depth, player_color)
    return _infer_unfinished_result(player_color, final_eval)


def _material_balance_cp(board: chess.Board, player: chess.Color) -> int:
    own = 0
    opponent = 0
    for piece_type, value in PIECE_VALUES_CP.items():
        own += len(board.pieces(piece_type, player)) * value
        opponent += len(board.pieces(piece_type, not player)) * value
    return own - opponent


def _sacrifice_cp(before: chess.Board, after: chess.Board, player: chess.Color) -> int:
    return max(0, _material_balance_cp(before, player) - _material_balance_cp(after, player))


def _is_spectacular_move(
    *,
    board_before: chess.Board,
    board_after: chess.Board,
    player_color: str,
    eval_before: EvalSnapshot,
    eval_after_played: EvalSnapshot,
    centipawn_loss: int,
) -> tuple[bool, int]:
    player = _chess_color(player_color)
    sacrifice = _sacrifice_cp(board_before, board_after, player)

    if sacrifice < SPECTACULAR_MIN_SACRIFICE_CP:
        return False, sacrifice
    if centipawn_loss > SPECTACULAR_MAX_CP_LOSS:
        return False, sacrifice
    if eval_before.cp >= SPECTACULAR_MAX_EVAL_BEFORE_CP:
        return False, sacrifice
    if eval_after_played.cp < SPECTACULAR_MIN_EVAL_AFTER_CP:
        return False, sacrifice
    if eval_after_played.mate is not None and eval_after_played.mate < 0:
        return False, sacrifice

    return True, sacrifice


def analyze_game(
    pgn_text: str,
    player_color: str,
) -> tuple[GameSummary, list[MoveIssue], list[MoveHighlight]]:
    """
    Walk the mainline, compare each played move to Stockfish's best move,
    and record inaccuracies, mistakes, blunders, and rare positive highlights.
    """
    game, summary = parse_pgn_game(pgn_text)
    board = game.board()
    issues: list[MoveIssue] = []
    highlights: list[MoveHighlight] = []
    depth = settings.stockfish_depth

    with chess.engine.SimpleEngine.popen_uci(settings.stockfish_path) as engine:
        ply = 0
        for move in game.mainline_moves():
            ply += 1
            color = _color_name(board)

            if color != player_color:
                board.push(move)
                continue

            info = engine.analyse(board, chess.engine.Limit(depth=depth))
            eval_before = _snapshot_before_move(info, player_color)
            pv = info.get("pv") or []
            best_move = pv[0] if pv else move

            board_best = board.copy()
            board_best.push(best_move)
            eval_after_best = _snapshot_after_move(board_best, engine, depth, player_color)

            board_played = board.copy()
            board_played.push(move)
            eval_after_played = _snapshot_after_move(
                board_played, engine, depth, player_color
            )

            mate_like_loss = _mate_like_centipawn_loss(eval_after_best, eval_after_played)
            centipawn_loss = (
                mate_like_loss
                if mate_like_loss is not None
                else _effective_centipawn_loss(eval_after_best, eval_after_played)
            )
            category = _classify_loss(centipawn_loss)
            missed_mate_note = _missed_mate_note(eval_after_best, eval_after_played)

            if category is not None:
                issues.append(
                    MoveIssue(
                        move_number=_full_move_number(ply),
                        ply=ply,
                        color=color,
                        player_move=board.san(move),
                        best_move=board.san(best_move),
                        eval_before_cp=eval_before.cp,
                        eval_after_best_cp=eval_after_best.cp,
                        eval_after_played_cp=eval_after_played.cp,
                        centipawn_loss=centipawn_loss,
                        category=category,
                        missed_mate=missed_mate_note is not None,
                        note=missed_mate_note,
                    )
                )
            else:
                spectacular, sacrifice = _is_spectacular_move(
                    board_before=board,
                    board_after=board_played,
                    player_color=player_color,
                    eval_before=eval_before,
                    eval_after_played=eval_after_played,
                    centipawn_loss=centipawn_loss,
                )
                if spectacular:
                    highlights.append(
                        MoveHighlight(
                            move_number=_full_move_number(ply),
                            ply=ply,
                            color=color,
                            player_move=board.san(move),
                            best_move=board.san(best_move),
                            eval_before_cp=eval_before.cp,
                            eval_after_played_cp=eval_after_played.cp,
                            centipawn_loss=centipawn_loss,
                            sacrifice_cp=sacrifice,
                            category=MoveHighlightCategory.SPECTACULAR,
                        )
                    )

            board.push(move)

        if _should_infer_result(summary):
            summary.result = _known_board_result(board)
            if summary.result is None or summary.result == "*":
                final_eval = _snapshot_after_move(board, engine, depth, player_color)
                summary.result = _infer_unfinished_result(player_color, final_eval)

    return summary, issues, highlights


def analyze_pgn_file(
    pgn_bytes: bytes,
    player_color: str,
) -> tuple[GameSummary, list[MoveIssue], list[MoveHighlight]]:
    text = pgn_bytes.decode("utf-8", errors="replace")
    return analyze_game(text, player_color)
