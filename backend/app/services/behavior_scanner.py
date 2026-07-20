from __future__ import annotations

import io
from collections import Counter
from dataclasses import dataclass, field

import chess
import chess.pgn

from app.db.repository import StoredGame
from app.models.schemas import MistakeCategory
from app.services.profile_aggregator import OPENING_MAX_MOVE, _phase_for_move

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
    tactic_interaction_counts: Counter = field(default_factory=Counter)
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
    tactic_game_counts: Counter = field(default_factory=Counter)
    tactic_interaction_counts: Counter = field(default_factory=Counter)
    phase_loss_counts: Counter = field(default_factory=Counter)


def _chess_color(player_color: str) -> chess.Color:
    return chess.WHITE if player_color == "white" else chess.BLACK


def _is_forcing_san(san: str) -> bool:
    return "x" in san or "+" in san or "#" in san


def _is_undefended_or_lost(board: chess.Board, square: chess.Square, player: chess.Color) -> bool:
    piece = board.piece_at(square)
    if piece is None or piece.color != player or piece.piece_type == chess.KING:
        return False
    opponent = not player
    attackers = board.attackers(opponent, square)
    if not attackers:
        return False
    defenders = board.attackers(player, square)
    return len(attackers) > len(defenders)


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


def scan_game(game: StoredGame) -> GameBehaviorSignals:
    """Derive rule-based behavioral signals from one stored game."""
    signals = GameBehaviorSignals()
    player = _chess_color(game.player_color)
    pgn_game = chess.pgn.read_game(io.StringIO(game.pgn_text))
    if pgn_game is None:
        return signals

    issue_by_ply = {issue.ply: issue for issue in game.issues}
    events_by_ply: dict[int, list] = {}
    for event in game.tactical_events:
        events_by_ply.setdefault(event.ply, []).append(event)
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

        if issue:
            if not game.tactical_events:
                for tag in issue.tactical_tags:
                    motif = {
                        "missed_fork": "fork",
                        "missed_skewer": "skewer",
                        "hung_piece": "hanging_piece",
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

        for event in events_by_ply.get(ply, []):
            signals.tactic_counts[event.motif] += 1
            signals.tactic_interaction_counts[(event.motif, event.player_interaction)] += 1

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
        agg.tactic_game_counts.update(game.tactic_counts.keys())
        agg.tactic_interaction_counts.update(game.tactic_interaction_counts)
        agg.phase_loss_counts.update(game.phase_loss_counts)
    return agg
