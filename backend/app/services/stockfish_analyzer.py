from __future__ import annotations

from dataclasses import dataclass

import chess
import chess.engine
import chess.pgn

from app.config import settings
from app.models.schemas import GameSummary, MistakeCategory, MoveIssue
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


def _color_name(board: chess.Board) -> str:
    return "white" if board.turn == chess.WHITE else "black"


def _full_move_number(ply: int) -> int:
    return (ply + 1) // 2


def analyze_game(pgn_text: str, player_color: str) -> tuple[GameSummary, list[MoveIssue]]:
    """
    Walk the mainline, compare each played move to Stockfish's best move,
    and record inaccuracies, mistakes, and blunders.
    """
    game, summary = parse_pgn_game(pgn_text)
    board = game.board()
    issues: list[MoveIssue] = []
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

            centipawn_loss = _effective_centipawn_loss(eval_after_best, eval_after_played)
            category = _classify_loss(centipawn_loss)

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
                    )
                )

            board.push(move)

    return summary, issues


def analyze_pgn_file(pgn_bytes: bytes, player_color: str) -> tuple[GameSummary, list[MoveIssue]]:
    text = pgn_bytes.decode("utf-8", errors="replace")
    return analyze_game(text, player_color)
