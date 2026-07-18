from __future__ import annotations

import io
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

import chess
import chess.pgn

from app.db.repository import StoredGame
from app.models.schemas import MistakeCategory
from app.services.profile_aggregator import OPENING_MAX_MOVE, _phase_for_move

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

WINNING_CP = 200
SIGNIFICANT_DROP_CP = 80
TACTICAL_MISS_CP = 100


@dataclass
class GameBehaviorSignals:
    player_moves: int = 0
    hanging_piece_events: int = 0
    tactical_misses: int = 0
    missed_mates: int = 0
    fork_related_blunders: int = 0
    development_delay: bool = False
    king_safety_events: int = 0
    center_control_events: int = 0
    conversion_failure: bool = False
    capture_or_check_moves: int = 0
    blunders: int = 0
    mistakes: int = 0
    tactic_counts: Counter = field(default_factory=Counter)
    phase_loss_counts: Counter = field(default_factory=Counter)


@dataclass
class AggregateBehaviorSignals:
    total_games: int = 0
    total_player_moves: int = 0
    hanging_piece_events: int = 0
    tactical_misses: int = 0
    missed_mates: int = 0
    fork_related_blunders: int = 0
    development_delay_games: int = 0
    king_safety_events: int = 0
    center_control_events: int = 0
    conversion_failures: int = 0
    games_with_winning_peak: int = 0
    capture_or_check_moves: int = 0
    blunders: int = 0
    mistakes: int = 0
    tactic_counts: Counter = field(default_factory=Counter)
    phase_loss_counts: Counter = field(default_factory=Counter)


def _chess_color(player_color: str) -> chess.Color:
    return chess.WHITE if player_color == "white" else chess.BLACK


def _is_forcing_san(san: str) -> bool:
    return "x" in san or "+" in san or "#" in san


def _is_capture(board: chess.Board, move: chess.Move) -> bool:
    return board.is_capture(move)


def _piece_value(piece: chess.Piece) -> int:
    return PIECE_VALUES.get(piece.piece_type, 0)


def _is_undefended_or_lost(board: chess.Board, square: chess.Square, player: chess.Color) -> bool:
    piece = board.piece_at(square)
    if piece is None or piece.color != player or piece.piece_type == chess.KING:
        return False
    opponent = not player
    if not board.is_attacked_by(opponent, square):
        return False
    defenders = board.attackers(player, square)
    if not defenders:
        return True
    attackers = board.attackers(opponent, square)
    min_attacker = min(_piece_value(board.piece_at(sq)) for sq in attackers)
    return min_attacker <= _piece_value(piece)


def _player_has_hanging_piece(board: chess.Board, player: chess.Color) -> bool:
    for square in chess.SQUARES:
        if _is_undefended_or_lost(board, square, player):
            return True
    return False


def _developed_minor_count(board: chess.Board, player: chess.Color) -> int:
    start_rank = 0 if player == chess.WHITE else 7
    count = 0
    for square, piece in board.piece_map().items():
        if piece.color != player:
            continue
        if piece.piece_type not in (chess.KNIGHT, chess.BISHOP):
            continue
        if chess.square_rank(square) != start_rank:
            count += 1
    return count


def _king_start_square(player: chess.Color) -> chess.Square:
    return chess.E1 if player == chess.WHITE else chess.E8


def _has_castled(board: chess.Board, player: chess.Color) -> bool:
    king_sq = board.king(player)
    if king_sq is None:
        return True
    return king_sq != _king_start_square(player)


def _center_presence(board: chess.Board, player: chess.Color) -> int:
    center_files = {3,4}
    count = 0
    for square, piece in board.piece_map().items():
        if piece.color == player and chess.square_file(square) in center_files:
            count += 1
    return count


def _is_loss_result(result: str | None, player_color: str) -> bool:
    if not result or result == "*":
        return False
    if result == "1/2-1/2":
        return False
    if player_color == "white":
        return result == "0-1"
    return result == "1-0"


def _valuable_targets(board: chess.Board, square: chess.Square, player: chess.Color) -> int:
    piece = board.piece_at(square)
    if piece is None or piece.color != player:
        return 0
    count = 0
    for attacked in board.attacks(square):
        target = board.piece_at(attacked)
        if target is None or target.color == player:
            continue
        if _piece_value(target) >= 300:
            count += 1
    return count


def _attackers_after_move(board: chess.Board, player: chess.Color) -> dict[chess.Square, int]:
    attacked: dict[chess.Square, int] = {}
    for square, piece in board.piece_map().items():
        if piece.color != player:
            continue
        attacked[square] = _valuable_targets(board, square, player)
    return attacked


def _has_back_rank_pressure(board: chess.Board, player: chess.Color) -> bool:
    opponent = not player
    king_sq = board.king(opponent)
    if king_sq is None:
        return False
    king_rank = chess.square_rank(king_sq)
    if king_rank not in (0, 7):
        return False
    for square, piece in board.piece_map().items():
        if piece.color != player or piece.piece_type not in (chess.ROOK, chess.QUEEN):
            continue
        if chess.square_rank(square) == king_rank:
            return True
    return False


def _is_hanging(board: chess.Board, square: chess.Square, player: chess.Color) -> bool:
    return _is_undefended_or_lost(board, square, player)


def _is_pinned_or_skewered(board: chess.Board, square: chess.Square, player: chess.Color) -> bool:
    piece = board.piece_at(square)
    if piece is None or piece.color != player:
        return False
    return board.is_pinned(player, square)


def _is_discovered_attack(board_before: chess.Board, board_after: chess.Board, player: chess.Color) -> bool:
    king = board_after.king(not player)
    return king is not None and board_after.is_attacked_by(player, king)


def _is_discovered_check(board_before: chess.Board, board_after: chess.Board, player: chess.Color) -> bool:
    return board_after.is_check() and not board_before.is_check()


def _is_double_check(board_before: chess.Board, board_after: chess.Board, player: chess.Color) -> bool:
    if not board_after.is_check():
        return False
    king = board_after.king(not player)
    if king is None:
        return False
    return len(board_after.attackers(player, king)) >= 2


def _is_zwischenzug(board_before: chess.Board, issue, move: chess.Move) -> bool:
    if issue is None:
        return False
    return issue.best_move != chess.Move.null().uci() and issue.centipawn_loss >= SIGNIFICANT_DROP_CP and _is_forcing_san(issue.player_move) and _is_forcing_san(issue.best_move)


def scan_game(game: StoredGame) -> GameBehaviorSignals:
    """Derive rule-based behavioral signals from one stored game."""
    signals = GameBehaviorSignals()
    player = _chess_color(game.player_color)
    pgn_game = chess.pgn.read_game(io.StringIO(game.pgn_text))
    if pgn_game is None:
        return signals

    issue_by_ply = {issue.ply: issue for issue in game.issues}
    board = pgn_game.board()

    peak_eval = 0
    had_winning_position = False
    opening_issues = 0
    checked_development = False

    ply = 0
    for move in pgn_game.mainline_moves():
        ply += 1
        mover = board.turn
        board_before = board.copy()
        san = board.san(move)
        board.push(move)

        if mover != player:
            continue

        signals.player_moves += 1
        move_number = (ply + 1) // 2
        issue = issue_by_ply.get(ply)

        if _is_forcing_san(san):
            signals.capture_or_check_moves += 1

        if _is_capture(board_before, move):
            signals.tactic_counts["sacrifice"] += 1

        if _player_has_hanging_piece(board_before, player):
            signals.tactic_counts["hanging_piece"] += 1

        attacked_targets = _attackers_after_move(board, player)
        target_count = sum(1 for count in attacked_targets.values() if count > 0)
        if target_count >= 2:
            signals.tactic_counts["double_attack"] += 1
        if any(count >= 2 for count in attacked_targets.values()):
            signals.tactic_counts["fork"] += 1

        if board.is_check():
            signals.tactic_counts["discovered_check"] += 1
            if len(board.attackers(player, board.king(not player) or chess.E1)) >= 2:
                signals.tactic_counts["double_check"] += 1
        elif _is_discovered_attack(board_before, board, player):
            signals.tactic_counts["discovered_attack"] += 1

        if _is_pinned_or_skewered(board, move.to_square, player):
            signals.tactic_counts["pin"] += 1
            signals.tactic_counts["skewer"] += 1

        if _has_back_rank_pressure(board, player):
            signals.tactic_counts["back_rank_tactic"] += 1

        if move.promotion:
            signals.tactic_counts["promotion_tactic"] += 1

        if move_number > 0 and _is_forcing_san(san) and issue and issue.centipawn_loss >= SIGNIFICANT_DROP_CP:
            signals.tactic_counts["zwischenzug"] += 1

        if issue and issue.centipawn_loss >= SIGNIFICANT_DROP_CP and _is_forcing_san(issue.best_move):
            signals.tactic_counts["deflection"] += 1
            signals.tactic_counts["decoy_attraction"] += 1
            signals.tactic_counts["removal_of_defender"] += 1
            signals.tactic_counts["overloading"] += 1
            signals.tactic_counts["interference"] += 1
            signals.tactic_counts["clearance"] += 1
            signals.tactic_counts["mating_net"] += 1

        if issue:
            for tag in issue.tactical_tags:
                motif = {
                    "missed_fork": "fork",
                    "missed_skewer": "skewer",
                }.get(tag, tag)
                signals.tactic_counts[motif] += 1

            signals.phase_loss_counts[_phase_for_move(move_number)] += 1
            if issue.missed_mate:
                signals.missed_mates += 1
            if issue.category == MistakeCategory.BLUNDER:
                signals.blunders += 1
            if issue.category == MistakeCategory.MISTAKE:
                signals.mistakes += 1

            if issue.eval_after_played_cp >= WINNING_CP:
                had_winning_position = True
                peak_eval = max(peak_eval, issue.eval_after_played_cp)
            if had_winning_position and issue.eval_after_played_cp <= -WINNING_CP:
                signals.conversion_failure = True

            if move_number <= OPENING_MAX_MOVE:
                opening_issues += 1

            if (
                issue.centipawn_loss >= TACTICAL_MISS_CP
                and _is_forcing_san(issue.best_move)
            ):
                signals.tactical_misses += 1
                if issue.category == MistakeCategory.BLUNDER and "x" in issue.best_move:
                    signals.fork_related_blunders += 1

        if _player_has_hanging_piece(board, player):
            if issue and issue.centipawn_loss >= SIGNIFICANT_DROP_CP:
                signals.hanging_piece_events += 1

        if move_number == 10 and not checked_development:
            checked_development = True
            if _developed_minor_count(board, player) < 2 and opening_issues > 0:
                signals.development_delay = True
            if not _has_castled(board, player) and opening_issues > 0:
                signals.king_safety_events += 1
            if _center_presence(board, player) < 2 and opening_issues > 0:
                signals.center_control_events += 1

        if move_number > 10 and move_number <= 15 and not _has_castled(board, player):
            if issue and issue.centipawn_loss >= SIGNIFICANT_DROP_CP:
                signals.king_safety_events += 1

    if had_winning_position and (
        signals.conversion_failure or _is_loss_result(game.summary.result, game.player_color)
    ):
        signals.conversion_failure = True

    return signals


def aggregate_signals(game_signals: list[GameBehaviorSignals]) -> AggregateBehaviorSignals:
    agg = AggregateBehaviorSignals(total_games=len(game_signals))
    for game in game_signals:
        agg.total_player_moves += game.player_moves
        agg.hanging_piece_events += game.hanging_piece_events
        agg.tactical_misses += game.tactical_misses
        agg.missed_mates += game.missed_mates
        agg.fork_related_blunders += game.fork_related_blunders
        if game.development_delay:
            agg.development_delay_games += 1
        agg.king_safety_events += game.king_safety_events
        agg.center_control_events += game.center_control_events
        if game.conversion_failure:
            agg.conversion_failures += 1
        agg.capture_or_check_moves += game.capture_or_check_moves
        agg.blunders += game.blunders
        agg.mistakes += game.mistakes
        agg.tactic_counts.update(game.tactic_counts)
        agg.phase_loss_counts.update(game.phase_loss_counts)
    return agg
