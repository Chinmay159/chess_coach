from __future__ import annotations

import io
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import chess
import chess.pgn

from app.db.repository import StoredGame
from app.models.schemas import MistakeCategory
from app.services.profile_aggregator import OPENING_MAX_MOVE, _phase_for_move
from app.models.profile_schemas import GamePhase

WINNING_CP = 200
STYLE_AHEAD_CP = 200
STYLE_BEHIND_CP = -200
SIGNIFICANT_DROP_CP = 80
TACTICAL_MISS_CP = 100

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 300,
    chess.BISHOP: 300,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}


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
    style_counts: Counter = field(default_factory=Counter)
    style_games: Counter = field(default_factory=Counter)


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
    style_counts: Counter = field(default_factory=Counter)
    style_game_counts: Counter = field(default_factory=Counter)


def _json_key_part(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    return value


def _restore_key_part(value: Any) -> Any:
    if value in {phase.value for phase in GamePhase}:
        return GamePhase(value)
    return value


def _counter_to_json(counter: Counter) -> list[dict[str, Any]]:
    return [
        {
            "key": (
                [_json_key_part(part) for part in key]
                if isinstance(key, tuple)
                else _json_key_part(key)
            ),
            "count": count,
        }
        for key, count in counter.items()
    ]


def _counter_from_json(items: list[dict[str, Any]]) -> Counter:
    counter = Counter()
    for item in items:
        key = item["key"]
        if isinstance(key, list):
            key = tuple(_restore_key_part(part) for part in key)
        else:
            key = _restore_key_part(key)
        counter[key] = item["count"]
    return counter


def behavior_signals_to_json(signals: GameBehaviorSignals) -> dict[str, Any]:
    return {
        "player_moves": signals.player_moves,
        "hanging_piece_events": signals.hanging_piece_events,
        "tactical_misses": signals.tactical_misses,
        "missed_mates": signals.missed_mates,
        "fork_related_blunders": signals.fork_related_blunders,
        "development_delay": signals.development_delay,
        "king_safety_events": signals.king_safety_events,
        "center_control_events": signals.center_control_events,
        "conversion_failure": signals.conversion_failure,
        "capture_or_check_moves": signals.capture_or_check_moves,
        "blunders": signals.blunders,
        "mistakes": signals.mistakes,
        "tactic_counts": _counter_to_json(signals.tactic_counts),
        "tactic_interaction_counts": _counter_to_json(signals.tactic_interaction_counts),
        "phase_loss_counts": _counter_to_json(signals.phase_loss_counts),
        "style_counts": _counter_to_json(signals.style_counts),
        "style_games": _counter_to_json(signals.style_games),
    }


def behavior_signals_from_json(payload: dict[str, Any]) -> GameBehaviorSignals:
    return GameBehaviorSignals(
        player_moves=payload.get("player_moves", 0),
        hanging_piece_events=payload.get("hanging_piece_events", 0),
        tactical_misses=payload.get("tactical_misses", 0),
        missed_mates=payload.get("missed_mates", 0),
        fork_related_blunders=payload.get("fork_related_blunders", 0),
        development_delay=payload.get("development_delay", False),
        king_safety_events=payload.get("king_safety_events", 0),
        center_control_events=payload.get("center_control_events", 0),
        conversion_failure=payload.get("conversion_failure", False),
        capture_or_check_moves=payload.get("capture_or_check_moves", 0),
        blunders=payload.get("blunders", 0),
        mistakes=payload.get("mistakes", 0),
        tactic_counts=_counter_from_json(payload.get("tactic_counts", [])),
        tactic_interaction_counts=_counter_from_json(payload.get("tactic_interaction_counts", [])),
        phase_loss_counts=_counter_from_json(payload.get("phase_loss_counts", [])),
        style_counts=_counter_from_json(payload.get("style_counts", [])),
        style_games=_counter_from_json(payload.get("style_games", [])),
    )


def _chess_color(player_color: str) -> chess.Color:
    return chess.WHITE if player_color == "white" else chess.BLACK


def _is_forcing_san(san: str) -> bool:
    return "x" in san or "+" in san or "#" in san


def _material_balance(board: chess.Board, player: chess.Color) -> int:
    total = 0
    for piece in board.piece_map().values():
        value = PIECE_VALUES[piece.piece_type]
        total += value if piece.color == player else -value
    return total


def _game_state(eval_cp: int) -> str:
    if eval_cp >= STYLE_AHEAD_CP:
        return "ahead"
    if eval_cp <= STYLE_BEHIND_CP:
        return "behind"
    return "equal"


def _is_recapture(board: chess.Board, move: chess.Move) -> bool:
    return (
        board.peek().to_square == move.to_square
        if board.move_stack
        else False
    )


def _is_check(board: chess.Board, move: chess.Move) -> bool:
    probe = board.copy(stack=False)
    probe.push(move)
    return probe.is_check()


def _captured_piece(board: chess.Board, move: chess.Move) -> chess.Piece | None:
    if board.is_en_passant(move):
        offset = -8 if board.turn == chess.WHITE else 8
        return board.piece_at(move.to_square + offset)
    return board.piece_at(move.to_square)


def _is_meaningful_capture(board: chess.Board, move: chess.Move) -> bool:
    moving_piece = board.piece_at(move.from_square)
    captured = _captured_piece(board, move)
    if moving_piece is None or captured is None:
        return False
    if _is_recapture(board, move):
        return False
    return PIECE_VALUES[captured.piece_type] >= PIECE_VALUES[moving_piece.piece_type] - 100


def _is_exchange_capture(board: chess.Board, move: chess.Move) -> bool:
    moving_piece = board.piece_at(move.from_square)
    captured = _captured_piece(board, move)
    if moving_piece is None or captured is None:
        return False
    if moving_piece.piece_type == chess.PAWN or captured.piece_type == chess.PAWN:
        return False
    if _is_recapture(board, move):
        return False
    return abs(PIECE_VALUES[moving_piece.piece_type] - PIECE_VALUES[captured.piece_type]) <= 200


def _is_queen_trade_capture(board: chess.Board, move: chess.Move) -> bool:
    moving_piece = board.piece_at(move.from_square)
    captured = _captured_piece(board, move)
    return (
        moving_piece is not None
        and captured is not None
        and moving_piece.piece_type == chess.QUEEN
        and captured.piece_type == chess.QUEEN
        and not _is_recapture(board, move)
    )


def _attacks_high_value_piece(board: chess.Board, move: chess.Move) -> bool:
    moving_piece = board.piece_at(move.from_square)
    if moving_piece is None:
        return False
    probe = board.copy(stack=False)
    probe.push(move)
    moved_piece = probe.piece_at(move.to_square)
    if moved_piece is None:
        return False
    for target_square in probe.attacks(move.to_square):
        target = probe.piece_at(target_square)
        if target is not None and target.color != moved_piece.color and PIECE_VALUES[target.piece_type] >= 500:
            return True
    return False


def _king_pressure_move(board: chess.Board, move: chess.Move, player: chess.Color) -> bool:
    enemy_king = board.king(not player)
    moving_piece = board.piece_at(move.from_square)
    if enemy_king is None or moving_piece is None:
        return False
    before_attackers = len(board.attackers(player, enemy_king))
    probe = board.copy(stack=False)
    probe.push(move)
    after_attackers = len(probe.attackers(player, enemy_king))
    if after_attackers > before_attackers:
        return True
    return (
        moving_piece.piece_type == chess.PAWN
        and abs(chess.square_file(move.to_square) - chess.square_file(enemy_king)) <= 1
        and (
            chess.square_rank(move.to_square) > chess.square_rank(move.from_square)
            if player == chess.WHITE
            else chess.square_rank(move.to_square) < chess.square_rank(move.from_square)
        )
    )


def _own_king_pawn_push(board: chess.Board, move: chess.Move, player: chess.Color) -> bool:
    own_king = board.king(player)
    moving_piece = board.piece_at(move.from_square)
    if own_king is None or moving_piece is None or moving_piece.piece_type != chess.PAWN:
        return False
    return (
        abs(chess.square_file(move.from_square) - chess.square_file(own_king)) <= 1
        and abs(chess.square_rank(move.from_square) - chess.square_rank(own_king)) <= 1
    )


def _is_sacrifice_choice(board: chess.Board, move: chess.Move, player: chess.Color) -> bool:
    before = _material_balance(board, player)
    probe = board.copy(stack=False)
    probe.push(move)
    after = _material_balance(probe, player)
    moved_piece = probe.piece_at(move.to_square)
    if moved_piece is not None and probe.is_attacked_by(not player, move.to_square):
        after -= PIECE_VALUES[moved_piece.piece_type]
    return before - after >= 250


def _is_risk_choice(board: chess.Board, move: chess.Move, player: chess.Color) -> bool:
    return _is_sacrifice_choice(board, move, player) or _own_king_pawn_push(board, move, player)


def _legal_style_options(board: chess.Board) -> list[chess.Move]:
    return list(board.legal_moves)


def _style_eval_for_ply(issue_by_ply: dict[int, object], ply: int) -> int:
    issue = issue_by_ply.get(ply)
    return int(issue.eval_before_cp) if issue is not None else 0


def _record_style_choice(
    signals: GameBehaviorSignals,
    game_style_keys: set[tuple[str, str]],
    *,
    key: str,
    state: str,
    opportunity: bool,
    chosen: bool,
) -> None:
    if not opportunity:
        return
    signals.style_counts[(key, "opportunities")] += 1
    signals.style_counts[(key, state, "opportunities")] += 1
    game_style_keys.add((key, "opportunities"))
    game_style_keys.add((key, state, "opportunities"))
    if chosen:
        signals.style_counts[(key, "choices")] += 1
        signals.style_counts[(key, state, "choices")] += 1
        game_style_keys.add((key, "choices"))
        game_style_keys.add((key, state, "choices"))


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
    game_style_keys: set[tuple[str, str]] = set()

    ply = 0
    for move in pgn_game.mainline_moves():
        ply += 1
        mover = board.turn
        board_before = board.copy()
        san = board.san(move)
        legal_options = _legal_style_options(board_before)
        board.push(move)

        if mover != player:
            continue

        signals.player_moves += 1
        move_number = (ply + 1) // 2
        issue = issue_by_ply.get(ply)
        eval_before = _style_eval_for_ply(issue_by_ply, ply)
        state = _game_state(eval_before)
        meaningful_choice = len(legal_options) > 1

        if meaningful_choice:
            found_tactical_event = any(
                event.player_interaction == "found"
                for event in events_by_ply.get(ply, [])
            )
            forcing_options = [
                option
                for option in legal_options
                if _is_check(board_before, option) or _is_meaningful_capture(board_before, option)
            ]
            initiative_options = [
                option
                for option in legal_options
                if _is_check(board_before, option) or _attacks_high_value_piece(board_before, option)
            ]
            tactical_options = [
                option for option in legal_options if _is_meaningful_capture(board_before, option)
            ]
            exchange_options = [
                option for option in legal_options if _is_exchange_capture(board_before, option)
            ]
            queen_trade_options = [
                option for option in legal_options if _is_queen_trade_capture(board_before, option)
            ]
            aggression_options = [
                option
                for option in legal_options
                if _king_pressure_move(board_before, option, player)
                or _attacks_high_value_piece(board_before, option)
            ]
            risk_options = [
                option for option in legal_options if _is_risk_choice(board_before, option, player)
            ]
            sacrifice_options = [
                option for option in legal_options if _is_sacrifice_choice(board_before, option, player)
            ]

            chosen_forcing = _is_check(board_before, move) or _is_meaningful_capture(board_before, move)
            chosen_exchange = _is_exchange_capture(board_before, move)
            chosen_queen_trade = _is_queen_trade_capture(board_before, move)
            chosen_initiative = _is_check(board_before, move) or _attacks_high_value_piece(board_before, move)
            chosen_aggression = _king_pressure_move(board_before, move, player) or _attacks_high_value_piece(board_before, move)
            blundered = issue is not None and issue.category == MistakeCategory.BLUNDER
            chosen_sacrifice = _is_sacrifice_choice(board_before, move, player) and not blundered
            chosen_risk = _is_risk_choice(board_before, move, player) and not blundered
            chosen_tactical = _is_meaningful_capture(board_before, move) or found_tactical_event
            counterplay_opportunity = state == "behind" and bool(initiative_options or forcing_options)
            chosen_counterplay = state == "behind" and (chosen_initiative or chosen_forcing)

            _record_style_choice(
                signals,
                game_style_keys,
                key="forcing",
                state=state,
                opportunity=bool(forcing_options),
                chosen=chosen_forcing,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="simplification",
                state=state,
                opportunity=bool(exchange_options),
                chosen=chosen_exchange,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="queen_trade",
                state=state,
                opportunity=bool(queen_trade_options),
                chosen=chosen_queen_trade,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="initiative",
                state=state,
                opportunity=bool(initiative_options),
                chosen=chosen_initiative,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="aggression",
                state=state,
                opportunity=bool(aggression_options),
                chosen=chosen_aggression,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="risk",
                state=state,
                opportunity=bool(risk_options),
                chosen=chosen_risk,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="sacrifice",
                state=state,
                opportunity=bool(sacrifice_options),
                chosen=chosen_sacrifice,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="tactical",
                state=state,
                opportunity=bool(tactical_options) or found_tactical_event,
                chosen=chosen_tactical,
            )
            _record_style_choice(
                signals,
                game_style_keys,
                key="counterplay",
                state=state,
                opportunity=counterplay_opportunity,
                chosen=chosen_counterplay,
            )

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

    signals.style_games.update(game_style_keys)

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
        agg.style_counts.update(game.style_counts)
        agg.style_game_counts.update(game.style_games)
    return agg
