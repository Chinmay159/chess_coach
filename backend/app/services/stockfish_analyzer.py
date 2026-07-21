from __future__ import annotations

from dataclasses import dataclass
import time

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
    TacticalEvent,
)
from app.services.pgn_parser import parse_pgn_game
from app.services.perf import perf_event, perf_span, perf_stat_summary, record_perf_stat
from app.services.tactical_detection import (
    TacticalCandidate,
    TacticalContext,
    TacticalDetectionResult,
    TacticalDetector,
    detect_tactical_events,
)


def _engine_analyse(
    engine: chess.engine.SimpleEngine,
    board: chess.Board,
    depth: int,
) -> chess.engine.InfoDict:
    started_at = time.perf_counter()
    try:
        return engine.analyse(board, chess.engine.Limit(depth=depth))
    finally:
        record_perf_stat("stockfish.analyse_ms", (time.perf_counter() - started_at) * 1000)

# Centipawn-loss thresholds (common chess-site conventions).
INACCURACY_CP = 50
MISTAKE_CP = 100
BLUNDER_CP = 200

MATE_CP = 10_000

# Positions above/below these cp values are treated as clearly winning/losing.
WINNING_CP = 150
LOSING_CP = -150
STRONGLY_WINNING_CP = 500

# When still winning (or still losing), cap how much a single move can hurt metrics.
MAX_WITHIN_WINNING_LOSS = 80
MAX_WITHIN_LOSING_LOSS = 80

# Softer penalty per ply when both lines are winning forced mates for the player.
MATE_PLY_DRIFT_CP = 12

# Stockfish sometimes reports a huge eval instead of an explicit mate score.
MATE_LIKE_CP = 9_900
# UI displays centipawns as pawns, so +4.91 is 491 cp. Treat mate-like
# evals dropping below +10.00 pawns as missed forced mate.
MISSED_MATE_SINGLE_DIGIT_PAWN_CP = 999
MISSED_MATE_BLUNDER_CP = BLUNDER_CP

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

PIN_ANCHOR_NAMES = {
    chess.KING: "king",
    chess.QUEEN: "queen",
    chess.ROOK: "rook",
}

FORK_TARGET_NAMES = {
    chess.KING: "king",
    chess.QUEEN: "queen",
    chess.ROOK: "rook",
    chess.BISHOP: "bishop",
    chess.KNIGHT: "knight",
}

SKEWER_TARGET_NAMES = {
    chess.KING: "king",
    chess.QUEEN: "queen",
    chess.ROOK: "rook",
    chess.BISHOP: "bishop",
    chess.KNIGHT: "knight",
}

RAY_DIRECTIONS = (
    (0, 1),
    (1, 1),
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, -1),
    (-1, 0),
    (-1, 1),
)

MIN_FORK_MATERIAL_GAIN_CP = 100
MIN_SKEWER_MATERIAL_GAIN_CP = 100
MIN_TRAPPED_MATERIAL_GAIN_CP = 100
MIN_DIRECT_MATERIAL_GAIN_CP = 100


@dataclass(frozen=True)
class EvalSnapshot:
    """Engine evaluation from the player's perspective."""

    cp: int
    mate: int | None  # >0 player delivers mate in N; <0 player gets mated in N


@dataclass(frozen=True)
class PinContext:
    pinned_square: chess.Square
    pinned_piece: chess.Piece
    anchor_square: chess.Square
    anchor_piece: chess.Piece
    attacker_piece: chess.Piece


@dataclass(frozen=True)
class ForkContext:
    attacker_piece: chess.Piece
    target_pieces: tuple[chess.Piece, ...]
    material_gain_cp: int


@dataclass(frozen=True)
class SkewerContext:
    attacker_piece: chess.Piece
    front_piece: chess.Piece
    back_piece: chess.Piece
    front_square: chess.Square
    back_square: chess.Square
    material_gain_cp: int


@dataclass(frozen=True)
class LineTarget:
    square: chess.Square
    piece: chess.Piece


@dataclass(frozen=True)
class HangingPieceContext:
    piece: chess.Piece
    attacker_pieces: tuple[chess.Piece, ...]
    defensive_resource_missed: bool = False


@dataclass(frozen=True)
class PromotionContext:
    promotion_piece_type: chess.PieceType


@dataclass(frozen=True)
class SacrificeContext:
    sacrificed_piece: chess.Piece
    captured_piece: chess.Piece


@dataclass(frozen=True)
class RemovalOfDefenderContext:
    attacker_piece: chess.Piece
    defender_piece: chess.Piece
    target_piece: chess.Piece


@dataclass(frozen=True)
class OverloadResponsibility:
    square: chess.Square
    piece: chess.Piece


@dataclass(frozen=True)
class OverloadContext:
    forcing_piece: chess.Piece
    defender_piece: chess.Piece
    defender_square: chess.Square
    first_responsibility: OverloadResponsibility
    lost_responsibility: OverloadResponsibility
    material_gain_cp: int
    validation_line: tuple[chess.Move, ...]


@dataclass(frozen=True)
class InterferenceContext:
    blocking_piece: chess.Piece
    defender_piece: chess.Piece
    target_piece: chess.Piece
    defender_square: chess.Square
    blocking_square: chess.Square
    target_square: chess.Square
    material_gain_cp: int
    validation_line: tuple[chess.Move, ...] = ()
    line_function: str = "piece defense"
    lost_defensive_responsibility: str = "target no longer protected by sliding defender"
    consequence_description: str = "material can be won"


@dataclass(frozen=True)
class DiscoveredAttackContext:
    moved_piece: chess.Piece
    slider_piece: chess.Piece
    target_piece: chess.Piece
    is_double_check: bool = False


@dataclass(frozen=True)
class TrappedPieceContext:
    attacker_piece: chess.Piece
    trapped_piece: chess.Piece
    material_gain_cp: int


def _chess_color(player_color: str) -> chess.Color:
    return chess.WHITE if player_color == "white" else chess.BLACK


def _square_after_step(square: chess.Square, file_step: int, rank_step: int) -> chess.Square | None:
    file = chess.square_file(square) + file_step
    rank = chess.square_rank(square) + rank_step
    if file < 0 or file > 7 or rank < 0 or rank > 7:
        return None
    return chess.square(file, rank)


def _slider_matches_direction(piece: chess.Piece, file_step: int, rank_step: int) -> bool:
    diagonal = file_step != 0 and rank_step != 0
    if piece.piece_type == chess.QUEEN:
        return True
    if diagonal:
        return piece.piece_type == chess.BISHOP
    return piece.piece_type == chess.ROOK


def _pin_contexts(board: chess.Board, player: chess.Color) -> dict[chess.Square, PinContext]:
    contexts: dict[chess.Square, PinContext] = {}
    for anchor_square, anchor_piece in board.piece_map().items():
        if anchor_piece.color != player or anchor_piece.piece_type not in PIN_ANCHOR_NAMES:
            continue

        for file_step, rank_step in RAY_DIRECTIONS:
            candidate_square: chess.Square | None = None
            square = _square_after_step(anchor_square, file_step, rank_step)

            while square is not None:
                piece = board.piece_at(square)
                if piece is None:
                    square = _square_after_step(square, file_step, rank_step)
                    continue

                if candidate_square is None:
                    if piece.color != player or piece.piece_type == chess.KING:
                        break
                    candidate_square = square
                    pinned_piece = piece
                    square = _square_after_step(square, file_step, rank_step)
                    continue

                if piece.color != player and _slider_matches_direction(piece, file_step, rank_step):
                    contexts[candidate_square] = PinContext(
                        pinned_square=candidate_square,
                        pinned_piece=pinned_piece,
                        anchor_square=anchor_square,
                        anchor_piece=anchor_piece,
                        attacker_piece=piece,
                    )
                break

    return contexts


def _pin_exposes_material_loss(board: chess.Board, context: PinContext, player: chess.Color) -> bool:
    if context.anchor_piece.piece_type == chess.KING:
        return True

    anchor_value = _piece_value_for_tactic(context.anchor_piece)
    attacker_value = _piece_value_for_tactic(context.attacker_piece)
    if anchor_value <= attacker_value:
        return False

    board_without_pinned_piece = board.copy(stack=False)
    board_without_pinned_piece.remove_piece_at(context.pinned_square)
    anchor_defenders = board_without_pinned_piece.attackers(player, context.anchor_square)

    if not anchor_defenders:
        return anchor_value > 0

    return anchor_value > attacker_value


def _pin_tactic_note(context: PinContext) -> str:
    pinned = chess.piece_name(context.attacker_piece.piece_type)
    anchor = PIN_ANCHOR_NAMES.get(context.anchor_piece.piece_type, "valuable piece")
    pinned_piece = chess.piece_name(context.pinned_piece.piece_type)
    return f"Your {pinned_piece} was pinned, preventing you from moving it. An enemy {pinned} was pinning it to your {anchor}."


def _pin_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
    centipawn_loss: int,
) -> tuple[list[str], str | None]:
    if centipawn_loss < MISTAKE_CP:
        return [], None

    contexts = _pin_contexts(board_before, player)
    if not contexts:
        return [], None

    context = contexts.get(best_move.from_square)
    if context is None:
        return [], None
    if not _pin_exposes_material_loss(board_before, context, player):
        return [], None

    return ["pin"], _pin_tactic_note(context)


def _fork_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
) -> ForkContext | None:
    board_after = board_before.copy()
    board_after.push(candidate_move)

    attacker = board_after.piece_at(candidate_move.to_square)
    if attacker is None or attacker.color != player:
        return None

    opponent_capturers = _legal_capture_attackers(
        board_after,
        candidate_move.to_square,
        not player,
    )
    target_items: list[tuple[int, chess.Piece]] = []
    for square in board_after.attacks(candidate_move.to_square):
        piece = board_after.piece_at(square)
        if (
            piece is not None
            and piece.color != player
            and piece.piece_type in FORK_TARGET_NAMES
            and square not in opponent_capturers
        ):
            target_items.append((_piece_value_for_tactic(piece), piece))

    if len(target_items) < 2:
        return None

    target_items.sort(key=lambda item: item[0], reverse=True)
    material_targets = [item for item in target_items if item[0] < MATE_CP]
    attacker_value = _piece_value_for_tactic(attacker)
    material_gain = 0
    if material_targets:
        material_gain = max(0, material_targets[0][0] - attacker_value)
    if material_gain < MIN_FORK_MATERIAL_GAIN_CP:
        return None

    return ForkContext(
        attacker_piece=attacker,
        target_pieces=tuple(item[1] for item in target_items[:2]),
        material_gain_cp=material_gain,
    )


def _fork_tactic_note(context: ForkContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    target_names = [
        FORK_TARGET_NAMES.get(piece.piece_type, chess.piece_name(piece.piece_type))
        for piece in context.target_pieces
    ]
    return f"You missed a fork: your {attacker} could have attacked their {target_names[0]} and {target_names[1]} at the same time."


def _piece_value_for_tactic(piece: chess.Piece) -> int:
    if piece.piece_type == chess.KING:
        return MATE_CP
    return PIECE_VALUES_CP.get(piece.piece_type, 0)


def _piece_has_legal_move_from(board: chess.Board, square: chess.Square, color: chess.Color) -> bool:
    probe = board.copy(stack=False)
    probe.turn = color
    return any(move.from_square == square for move in probe.legal_moves)


def _captured_piece_for_move(board: chess.Board, move: chess.Move) -> chess.Piece | None:
    if board.is_en_passant(move):
        target_square = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
        return board.piece_at(target_square)
    return board.piece_at(move.to_square)


def _fork_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _fork_context(board_before, best_move, player)
    if best_context is None:
        return [], None

    played_context = _fork_context(board_before, played_move, player)
    if played_context is not None:
        return [], None

    return ["fork"], _fork_tactic_note(best_context)


def _opponent_fork_tactic_note(context: ForkContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    target_names = [
        FORK_TARGET_NAMES.get(piece.piece_type, chess.piece_name(piece.piece_type))
        for piece in context.target_pieces
    ]
    return f"Your move allowed a fork: their {attacker} can attack your {target_names[0]} and {target_names[1]} at the same time."


def _opponent_fork_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _fork_context(board_after_played, opponent_reply, not player)
    if context is None:
        return [], None

    return ["missed_fork"], _opponent_fork_tactic_note(context)


def _skewer_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
) -> SkewerContext | None:
    board_after = board_before.copy()
    board_after.push(candidate_move)

    attacker = board_after.piece_at(candidate_move.to_square)
    if (
        attacker is None
        or attacker.color != player
        or attacker.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
    ):
        return None
    for capture_square in _legal_capture_attackers(board_after, candidate_move.to_square, not player):
        capturing_piece = board_after.piece_at(capture_square)
        if capturing_piece is not None and _piece_value_for_tactic(capturing_piece) <= _piece_value_for_tactic(attacker):
            return None

    for file_step, rank_step in RAY_DIRECTIONS:
        if not _slider_matches_direction(attacker, file_step, rank_step):
            continue

        front_target: LineTarget | None = None
        square = _square_after_step(candidate_move.to_square, file_step, rank_step)

        while square is not None:
            piece = board_after.piece_at(square)
            if piece is None:
                square = _square_after_step(square, file_step, rank_step)
                continue

            if piece.color == player:
                break

            if front_target is None:
                if piece.piece_type not in SKEWER_TARGET_NAMES:
                    break
                front_target = LineTarget(square=square, piece=piece)
                square = _square_after_step(square, file_step, rank_step)
                continue

            if piece.piece_type in SKEWER_TARGET_NAMES:
                front_value = _piece_value_for_tactic(front_target.piece)
                back_value = _piece_value_for_tactic(piece)
                if front_value <= back_value:
                    break
                if not _piece_has_legal_move_from(board_after, front_target.square, not player):
                    break
                material_gain = _piece_value_for_tactic(piece) - _piece_value_for_tactic(attacker)
                if material_gain < MIN_SKEWER_MATERIAL_GAIN_CP:
                    break
                return SkewerContext(
                    attacker_piece=attacker,
                    front_piece=front_target.piece,
                    back_piece=piece,
                    front_square=front_target.square,
                    back_square=square,
                    material_gain_cp=material_gain,
                )
            break

    return None


def _skewer_tactic_note(context: SkewerContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    front = SKEWER_TARGET_NAMES.get(context.front_piece.piece_type, chess.piece_name(context.front_piece.piece_type))
    back = SKEWER_TARGET_NAMES.get(context.back_piece.piece_type, chess.piece_name(context.back_piece.piece_type))
    return f"You missed a skewer: your {attacker} could have attacked their {front}, with their {back} lined up behind it."


def _skewer_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _skewer_context(board_before, best_move, player)
    if best_context is None:
        return [], None

    played_context = _skewer_context(board_before, played_move, player)
    if played_context is not None:
        return [], None

    return ["skewer"], _skewer_tactic_note(best_context)


def _opponent_skewer_tactic_note(context: SkewerContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    front = SKEWER_TARGET_NAMES.get(context.front_piece.piece_type, chess.piece_name(context.front_piece.piece_type))
    back = SKEWER_TARGET_NAMES.get(context.back_piece.piece_type, chess.piece_name(context.back_piece.piece_type))
    return f"Your move allowed a skewer: their {attacker} can attack your {front}, with your {back} lined up behind it."


def _opponent_skewer_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _skewer_context(board_after_played, opponent_reply, not player)
    if context is None:
        return [], None

    return ["missed_skewer"], _opponent_skewer_tactic_note(context)


def _legal_capture_attackers(
    board: chess.Board,
    target_square: chess.Square,
    attacker_color: chess.Color,
) -> set[chess.Square]:
    probe = board.copy(stack=False)
    probe.turn = attacker_color
    attackers: set[chess.Square] = set()
    for move in probe.legal_moves:
        if move.to_square != target_square:
            continue
        if not probe.is_capture(move):
            continue
        attackers.add(move.from_square)
    return attackers


def _profitable_capture_attackers(
    board: chess.Board,
    target_square: chess.Square,
    attacker_color: chess.Color,
    min_gain_cp: int = MIN_DIRECT_MATERIAL_GAIN_CP,
) -> set[chess.Square]:
    target_piece = board.piece_at(target_square)
    if target_piece is None or target_piece.color == attacker_color:
        return set()

    target_value = _piece_value_for_tactic(target_piece)
    attackers: set[chess.Square] = set()
    for attacker_square in _legal_capture_attackers(board, target_square, attacker_color):
        attacker_piece = board.piece_at(attacker_square)
        if attacker_piece is None:
            continue
        if target_value - _piece_value_for_tactic(attacker_piece) >= min_gain_cp:
            attackers.add(attacker_square)
    return attackers


def _is_hanging_piece(board: chess.Board, square: chess.Square, color: chess.Color) -> bool:
    return _hanging_piece_context(board, square, color) is not None


def _hanging_piece_context(
    board: chess.Board,
    square: chess.Square,
    color: chess.Color,
) -> HangingPieceContext | None:
    piece = board.piece_at(square)
    if piece is None or piece.color != color or piece.piece_type == chess.KING:
        return None
    attackers = _profitable_capture_attackers(board, square, not color)
    if not attackers:
        return None
    defenders = board.attackers(color, square)
    if len(attackers) <= len(defenders):
        return None

    attacker_pieces = [
        attacker_piece
        for attacker_square in attackers
        if (attacker_piece := board.piece_at(attacker_square)) is not None
    ]
    attacker_pieces.sort(key=_piece_value_for_tactic, reverse=True)
    return HangingPieceContext(piece=piece, attacker_pieces=tuple(attacker_pieces))


def _piece_list_text(pieces: tuple[chess.Piece, ...]) -> str:
    names = [chess.piece_name(piece.piece_type) for piece in pieces]
    if not names:
        return "enemy pieces"
    if len(names) == 1:
        return f"a {names[0]}"
    if len(names) == 2:
        return f"a {names[0]} and a {names[1]}"
    return ", ".join(f"a {name}" for name in names[:-1]) + f", and a {names[-1]}"


def _missed_hanging_piece_tactic_note(context: HangingPieceContext) -> str:
    piece = chess.piece_name(context.piece.piece_type)
    attackers = _piece_list_text(context.attacker_pieces)
    return f"You missed a hanging piece: their {piece} was attacked by {attackers}."


def _missed_hanging_piece_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if not board_before.is_capture(best_move):
        return [], None

    target_square = best_move.to_square
    if board_before.is_en_passant(best_move):
        target_square = chess.square(chess.square_file(best_move.to_square), chess.square_rank(best_move.from_square))

    target_piece = board_before.piece_at(target_square)
    if target_piece is None or target_piece.color == player:
        return [], None

    context = _hanging_piece_context(board_before, target_square, not player)
    if context is None:
        return [], None

    if board_before.is_capture(played_move):
        played_target_square = played_move.to_square
        if board_before.is_en_passant(played_move):
            played_target_square = chess.square(chess.square_file(played_move.to_square), chess.square_rank(played_move.from_square))
        if played_target_square == target_square:
            return [], None

    return ["hanging_piece"], _missed_hanging_piece_tactic_note(context)


def _own_hanging_piece_tactic_note(context: HangingPieceContext) -> str:
    piece = chess.piece_name(context.piece.piece_type)
    attackers = _piece_list_text(context.attacker_pieces)
    if context.defensive_resource_missed:
        return f"You missed a defensive resource: your {piece} needed protection, but after your move it was still attacked by {attackers}."
    return f"You left your {piece} hanging: it was attacked by {attackers}."


def _own_hanging_piece_tactical_tags(
    board_before: chess.Board,
    board_after_played: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    hanging: list[HangingPieceContext] = []
    board_after_best = board_before.copy()
    board_after_best.push(best_move)
    played_piece = board_before.piece_at(played_move.from_square)
    played_capture = _captured_piece_for_move(board_before, played_move)

    for square, piece in board_after_played.piece_map().items():
        if piece.color != player or piece.piece_type in (chess.KING, chess.PAWN):
            continue
        context = _hanging_piece_context(board_after_played, square, player)
        if context is None:
            continue
        if (
            square == played_move.to_square
            and played_piece is not None
            and played_capture is not None
            and played_capture.color != player
            and _piece_value_for_tactic(played_capture) >= _piece_value_for_tactic(played_piece)
        ):
            continue

        was_already_hanging = square != played_move.to_square and _is_hanging_piece(
            board_before,
            square,
            player,
        )
        if was_already_hanging:
            best_context = _hanging_piece_context(board_after_best, square, player)
            if best_context is not None:
                continue
            context = HangingPieceContext(
                piece=context.piece,
                attacker_pieces=context.attacker_pieces,
                defensive_resource_missed=True,
            )
        hanging.append(context)

    if not hanging:
        return [], None

    hanging.sort(key=lambda context: _piece_value_for_tactic(context.piece), reverse=True)
    return ["hung_piece"], _own_hanging_piece_tactic_note(hanging[0])


def _piece_has_safe_escape(
    board: chess.Board,
    square: chess.Square,
    trapped_color: chess.Color,
    attacker_color: chess.Color,
) -> bool:
    probe = board.copy(stack=False)
    probe.turn = trapped_color
    for escape in probe.legal_moves:
        if escape.from_square != square:
            continue

        escaped = probe.copy(stack=False)
        escaped.push(escape)
        escaped_piece = escaped.piece_at(escape.to_square)
        if escaped_piece is None or escaped_piece.color != trapped_color:
            continue
        if not _legal_capture_attackers(escaped, escape.to_square, attacker_color):
            return True

    return False


def _trapped_piece_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
) -> TrappedPieceContext | None:
    board_after = board_before.copy()
    board_after.push(candidate_move)

    attacker = board_after.piece_at(candidate_move.to_square)
    if attacker is None or attacker.color != player:
        return None
    if _legal_capture_attackers(board_after, candidate_move.to_square, not player):
        return None

    attacker_value = _piece_value_for_tactic(attacker)
    trapped_candidates: list[tuple[int, chess.Piece, int]] = []
    for target_square in board_after.attacks(candidate_move.to_square):
        target_piece = board_after.piece_at(target_square)
        if (
            target_piece is None
            or target_piece.color == player
            or target_piece.piece_type in (chess.KING, chess.PAWN)
        ):
            continue
        if candidate_move.to_square not in _legal_capture_attackers(
            board_after,
            target_square,
            player,
        ):
            continue
        target_value = _piece_value_for_tactic(target_piece)
        material_gain = target_value - attacker_value
        if material_gain < MIN_TRAPPED_MATERIAL_GAIN_CP:
            continue
        if _piece_has_safe_escape(board_after, target_square, not player, player):
            continue
        trapped_candidates.append((target_value, target_piece, material_gain))

    if not trapped_candidates:
        return None

    trapped_candidates.sort(key=lambda item: item[0], reverse=True)
    return TrappedPieceContext(
        attacker_piece=attacker,
        trapped_piece=trapped_candidates[0][1],
        material_gain_cp=trapped_candidates[0][2],
    )


def _trapped_piece_tactic_note(context: TrappedPieceContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    trapped = chess.piece_name(context.trapped_piece.piece_type)
    return f"You could have trapped their {trapped}! Your {attacker} could have attacked their {trapped}, and that {trapped} had no safe escape squares."


def _trapped_piece_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _trapped_piece_context(board_before, best_move, player)
    if best_context is None:
        return [], None

    played_context = _trapped_piece_context(board_before, played_move, player)
    if played_context is not None:
        return [], None

    return ["trapped_piece"], _trapped_piece_tactic_note(best_context)


def _opponent_trapped_piece_tactic_note(context: TrappedPieceContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    trapped = chess.piece_name(context.trapped_piece.piece_type)
    return f"Your move allowed your {trapped} to be trapped! Their {attacker} can attack your {trapped}, and that {trapped} has no safe escape squares."


def _opponent_trapped_piece_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _trapped_piece_context(board_after_played, opponent_reply, not player)
    if context is None:
        return [], None

    return ["trapped_piece"], _opponent_trapped_piece_tactic_note(context)


def _promotion_tactic_note(context: PromotionContext) -> str:
    promoted_piece = chess.piece_name(context.promotion_piece_type)
    return f"You missed a promotion tactic: your pawn should have promoted to a {promoted_piece}."


def _promotion_tactical_tags(
    best_move: chess.Move,
    played_move: chess.Move,
) -> tuple[list[str], str | None]:
    if best_move.promotion is None:
        return [], None
    if played_move.promotion == best_move.promotion:
        return [], None

    return ["promotion_tactic"], _promotion_tactic_note(
        PromotionContext(promotion_piece_type=best_move.promotion)
    )


def _opponent_promotion_tactic_note(context: PromotionContext) -> str:
    promoted_piece = chess.piece_name(context.promotion_piece_type)
    return f"Your move allowed their pawn to promote to a {promoted_piece}. Check advanced passed pawns before making a move that gives the opponent the turn."


def _opponent_promotion_tactical_tags(
    opponent_reply: chess.Move | None,
) -> tuple[list[str], str | None]:
    if opponent_reply is None or opponent_reply.promotion is None:
        return [], None

    return ["promotion_tactic"], _opponent_promotion_tactic_note(
        PromotionContext(promotion_piece_type=opponent_reply.promotion)
    )


def _sacrifice_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
) -> SacrificeContext | None:
    sacrificed_piece = board_before.piece_at(candidate_move.from_square)
    captured_piece = _captured_piece_for_move(board_before, candidate_move)
    if (
        sacrificed_piece is None
        or sacrificed_piece.color != player
        or sacrificed_piece.piece_type == chess.KING
        or captured_piece is None
        or captured_piece.color == player
    ):
        return None

    sacrificed_value = _piece_value_for_tactic(sacrificed_piece)
    captured_value = _piece_value_for_tactic(captured_piece)
    if sacrificed_value < SPECTACULAR_MIN_SACRIFICE_CP:
        return None
    if sacrificed_value - captured_value < 200:
        return None

    board_after = board_before.copy()
    board_after.push(candidate_move)
    opponent_recapturers = _legal_capture_attackers(board_after, candidate_move.to_square, not player)
    if not opponent_recapturers:
        return None
    for recapturer_square in opponent_recapturers:
        recapture = chess.Move(recapturer_square, candidate_move.to_square)
        if recapture not in board_after.legal_moves:
            continue
        board_after_recapture = board_after.copy()
        board_after_recapture.push(recapture)
        if _legal_capture_attackers(board_after_recapture, candidate_move.to_square, player):
            return None

    return SacrificeContext(
        sacrificed_piece=sacrificed_piece,
        captured_piece=captured_piece,
    )


def _sacrifice_tactic_note(context: SacrificeContext) -> str:
    sacrificed = chess.piece_name(context.sacrificed_piece.piece_type)
    captured = chess.piece_name(context.captured_piece.piece_type)
    return f"You missed a sacrifice: your {sacrificed} should have taken their {captured}, even though that {sacrificed} could be captured afterward."


def _sacrifice_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _sacrifice_context(board_before, best_move, player)
    if best_context is None:
        return [], None

    played_context = _sacrifice_context(board_before, played_move, player)
    if played_context is not None:
        return [], None

    return ["sacrifice"], _sacrifice_tactic_note(best_context)


def _opponent_sacrifice_tactic_note(context: SacrificeContext) -> str:
    sacrificed = chess.piece_name(context.sacrificed_piece.piece_type)
    captured = chess.piece_name(context.captured_piece.piece_type)
    return f"Your move allowed a sacrifice: their {sacrificed} can take your {captured}, even if that {sacrificed} can be captured afterward."


def _opponent_sacrifice_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _sacrifice_context(board_after_played, opponent_reply, not player)
    if context is None:
        return [], None

    return ["sacrifice"], _opponent_sacrifice_tactic_note(context)


def _removal_of_defender_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
) -> RemovalOfDefenderContext | None:
    attacker_piece = board_before.piece_at(candidate_move.from_square)
    defender_piece = _captured_piece_for_move(board_before, candidate_move)
    if (
        attacker_piece is None
        or attacker_piece.color != player
        or defender_piece is None
        or defender_piece.color == player
    ):
        return None

    defended_targets: list[tuple[int, chess.Square, chess.Piece]] = []
    for target_square, target_piece in board_before.piece_map().items():
        if (
            target_piece.color != defender_piece.color
            or target_piece.piece_type == chess.KING
            or target_square == candidate_move.to_square
        ):
            continue
        if candidate_move.to_square not in board_before.attackers(defender_piece.color, target_square):
            continue
        if _piece_value_for_tactic(target_piece) < 300:
            continue

        board_after = board_before.copy()
        board_after.push(candidate_move)
        piece_after = board_after.piece_at(target_square)
        if piece_after is None or piece_after.color != defender_piece.color:
            continue
        if _is_hanging_piece(board_after, target_square, defender_piece.color):
            defended_targets.append(
                (_piece_value_for_tactic(target_piece), target_square, target_piece)
            )

    if not defended_targets:
        return None

    defended_targets.sort(reverse=True, key=lambda item: item[0])
    return RemovalOfDefenderContext(
        attacker_piece=attacker_piece,
        defender_piece=defender_piece,
        target_piece=defended_targets[0][2],
    )


def _removal_of_defender_tactic_note(context: RemovalOfDefenderContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    defender = chess.piece_name(context.defender_piece.piece_type)
    target = chess.piece_name(context.target_piece.piece_type)
    return f"You missed removal of the defender: your {attacker} should have captured their {defender}, removing protection from their {target}."


def _removal_of_defender_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _removal_of_defender_context(board_before, best_move, player)
    if best_context is None:
        return [], None

    played_context = _removal_of_defender_context(board_before, played_move, player)
    if played_context is not None:
        return [], None

    return ["removal_of_defender"], _removal_of_defender_tactic_note(best_context)


def _opponent_removal_of_defender_tactic_note(context: RemovalOfDefenderContext) -> str:
    attacker = chess.piece_name(context.attacker_piece.piece_type)
    defender = chess.piece_name(context.defender_piece.piece_type)
    target = chess.piece_name(context.target_piece.piece_type)
    return f"Your move allowed removal of the defender: their {attacker} can capture your {defender}, leaving your {target} vulnerable."


def _opponent_removal_of_defender_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _removal_of_defender_context(board_after_played, opponent_reply, not player)
    if context is None:
        return [], None

    return ["removal_of_defender"], _opponent_removal_of_defender_tactic_note(context)


def _overload_responsibilities(
    board: chess.Board,
    defender_square: chess.Square,
    defender_piece: chess.Piece,
) -> tuple[OverloadResponsibility, ...]:
    responsibilities: list[OverloadResponsibility] = []
    for square, piece in board.piece_map().items():
        if (
            square == defender_square
            or piece.color != defender_piece.color
            or piece.piece_type == chess.KING
            or _piece_value_for_tactic(piece) < PIECE_VALUES_CP[chess.BISHOP]
        ):
            continue
        if defender_square in board.attackers(defender_piece.color, square):
            responsibilities.append(OverloadResponsibility(square=square, piece=piece))
    responsibilities.sort(key=lambda item: _piece_value_for_tactic(item.piece), reverse=True)
    return tuple(responsibilities)


def _tracked_responsibility_after_move(
    board: chess.Board,
    responsibility: OverloadResponsibility,
    move: chess.Move,
) -> OverloadResponsibility | None:
    if move.from_square == responsibility.square:
        piece = board.piece_at(move.from_square)
        if piece is None:
            return None
        return OverloadResponsibility(square=move.to_square, piece=piece)
    captured_piece = _captured_piece_for_move(board, move)
    if move.to_square == responsibility.square and captured_piece is not None:
        return None
    return responsibility


def _overload_pv_material_gain(
    board_after: chess.Board,
    defender_square: chess.Square,
    first_responsibility: OverloadResponsibility,
    other_responsibilities: tuple[OverloadResponsibility, ...],
    player: chess.Color,
    forcing_piece: chess.Piece,
    continuation: tuple[chess.Move, ...],
    max_plies: int = 6,
) -> tuple[OverloadResponsibility | None, int, tuple[chess.Move, ...]]:
    if not continuation:
        return None, 0, ()

    probe = board_after.copy(stack=False)
    tracked_defender_square = defender_square
    tracked_responsibilities = list(other_responsibilities)
    line: list[chess.Move] = []
    defender_committed = False

    for move in continuation[:max_plies]:
        if move not in probe.legal_moves:
            break

        mover = probe.turn
        captured_piece = _captured_piece_for_move(probe, move)
        line.append(move)

        if move.from_square == tracked_defender_square:
            tracked_defender_square = move.to_square
            defender_committed = True
        if (
            move.to_square == first_responsibility.square
            and captured_piece is not None
            and captured_piece.piece_type == forcing_piece.piece_type
        ):
            defender_committed = True

        for responsibility in tracked_responsibilities:
            if (
                defender_committed
                and mover == player
                and move.to_square == responsibility.square
                and captured_piece is not None
                and captured_piece.color != player
                and captured_piece.piece_type == responsibility.piece.piece_type
            ):
                material_gain = max(
                    0,
                    _piece_value_for_tactic(first_responsibility.piece)
                    + _piece_value_for_tactic(responsibility.piece)
                    - _piece_value_for_tactic(forcing_piece),
                )
                return responsibility, material_gain, tuple(line)

        updated: list[OverloadResponsibility] = []
        for responsibility in tracked_responsibilities:
            tracked = _tracked_responsibility_after_move(probe, responsibility, move)
            if tracked is not None:
                updated.append(tracked)
        tracked_responsibilities = updated

        probe.push(move)

    return None, 0, tuple(line)


def _overload_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
    continuation: tuple[chess.Move, ...] = (),
) -> OverloadContext | None:
    forcing_piece = board_before.piece_at(candidate_move.from_square)
    captured_piece = _captured_piece_for_move(board_before, candidate_move)
    if (
        forcing_piece is None
        or forcing_piece.color != player
        or captured_piece is None
        or captured_piece.color == player
        or captured_piece.piece_type == chess.KING
        or _piece_value_for_tactic(captured_piece) < PIECE_VALUES_CP[chess.BISHOP]
    ):
        return None

    defender_items: list[tuple[int, OverloadContext]] = []
    first_responsibility = OverloadResponsibility(
        square=candidate_move.to_square,
        piece=captured_piece,
    )
    board_after = board_before.copy(stack=False)
    board_after.push(candidate_move)

    for defender_square in board_before.attackers(captured_piece.color, candidate_move.to_square):
        defender_piece = board_before.piece_at(defender_square)
        if defender_piece is None or defender_piece.piece_type == chess.KING:
            continue
        responsibilities = _overload_responsibilities(board_before, defender_square, defender_piece)
        other_responsibilities = tuple(
            responsibility
            for responsibility in responsibilities
            if responsibility.square != candidate_move.to_square
        )
        if len(other_responsibilities) < 1:
            continue

        lost_responsibility, material_gain, validation_line = _overload_pv_material_gain(
            board_after,
            defender_square,
            first_responsibility,
            other_responsibilities,
            player,
            forcing_piece,
            continuation,
        )
        if lost_responsibility is None or material_gain < MIN_DIRECT_MATERIAL_GAIN_CP:
            continue

        defender_items.append(
            (
                material_gain,
                OverloadContext(
                    forcing_piece=forcing_piece,
                    defender_piece=defender_piece,
                    defender_square=defender_square,
                    first_responsibility=first_responsibility,
                    lost_responsibility=lost_responsibility,
                    material_gain_cp=material_gain,
                    validation_line=validation_line,
                ),
            )
        )

    if not defender_items:
        return None
    defender_items.sort(key=lambda item: item[0], reverse=True)
    return defender_items[0][1]


def _overload_tactic_note(context: OverloadContext) -> str:
    defender = chess.piece_name(context.defender_piece.piece_type)
    first = chess.piece_name(context.first_responsibility.piece.piece_type)
    lost = chess.piece_name(context.lost_responsibility.piece.piece_type)
    return f"You missed an overload tactic: their {defender} had to defend both their {first} and {lost}, and the best move would have overloaded it."


def _opponent_overload_tactic_note(context: OverloadContext) -> str:
    defender = chess.piece_name(context.defender_piece.piece_type)
    first = chess.piece_name(context.first_responsibility.piece.piece_type)
    lost = chess.piece_name(context.lost_responsibility.piece.piece_type)
    return f"Your move allowed an overload tactic: your {defender} had to defend both your {first} and {lost}, and it could not keep both protected."


def _ray_step_between(start: chess.Square, end: chess.Square) -> tuple[int, int] | None:
    file_delta = chess.square_file(end) - chess.square_file(start)
    rank_delta = chess.square_rank(end) - chess.square_rank(start)
    file_step = 0 if file_delta == 0 else (1 if file_delta > 0 else -1)
    rank_step = 0 if rank_delta == 0 else (1 if rank_delta > 0 else -1)
    if file_delta == 0 and rank_delta == 0:
        return None
    if file_delta != 0 and rank_delta != 0 and abs(file_delta) != abs(rank_delta):
        return None
    return file_step, rank_step


def _square_lies_between(start: chess.Square, middle: chess.Square, end: chess.Square) -> bool:
    step = _ray_step_between(start, end)
    if step is None:
        return False
    file_step, rank_step = step
    square = _square_after_step(start, file_step, rank_step)
    while square is not None and square != end:
        if square == middle:
            return True
        square = _square_after_step(square, file_step, rank_step)
    return False


def _line_has_blocker_between(
    board: chess.Board,
    start: chess.Square,
    end: chess.Square,
    ignored_square: chess.Square | None = None,
) -> bool:
    step = _ray_step_between(start, end)
    if step is None:
        return False
    square = _square_after_step(start, *step)
    while square is not None and square != end:
        if square != ignored_square and board.piece_at(square) is not None:
            return True
        square = _square_after_step(square, *step)
    return False


def _interference_material_gain(
    board_after: chess.Board,
    target_square: chess.Square,
    player: chess.Color,
    target_piece: chess.Piece,
) -> int:
    if not _is_hanging_piece(board_after, target_square, not player):
        return 0
    attackers = _profitable_capture_attackers(board_after, target_square, player)
    if not attackers:
        return 0
    cheapest_attacker_value = min(
        _piece_value_for_tactic(attacker_piece)
        for attacker_square in attackers
        if (attacker_piece := board_after.piece_at(attacker_square)) is not None
    )
    return max(0, _piece_value_for_tactic(target_piece) - cheapest_attacker_value)


def _interference_pv_material_gain(
    board_after: chess.Board,
    target_square: chess.Square,
    player: chess.Color,
    target_piece: chess.Piece,
    continuation: tuple[chess.Move, ...],
    max_plies: int = 6,
) -> tuple[int, tuple[chess.Move, ...]]:
    if not continuation:
        return 0, ()

    probe = board_after.copy(stack=False)
    tracked_square = target_square
    tracked_piece = target_piece
    line: list[chess.Move] = []

    for move in continuation[:max_plies]:
        if move not in probe.legal_moves:
            break

        captured_piece = _captured_piece_for_move(probe, move)
        mover = probe.turn
        line.append(move)

        if (
            mover == player
            and captured_piece is not None
            and captured_piece.color != player
            and captured_piece.piece_type == tracked_piece.piece_type
            and move.to_square == tracked_square
        ):
            attacker = probe.piece_at(move.from_square)
            attacker_value = _piece_value_for_tactic(attacker) if attacker is not None else 0
            return max(0, _piece_value_for_tactic(tracked_piece) - attacker_value), tuple(line)

        if move.from_square == tracked_square:
            tracked_square = move.to_square

        probe.push(move)
        piece_after = probe.piece_at(tracked_square)
        if piece_after is None or piece_after.color == player:
            break

    return 0, tuple(line)


def _pawn_advance_step(color: chess.Color) -> int:
    return 1 if color == chess.WHITE else -1


def _is_passed_pawn(board: chess.Board, square: chess.Square, color: chess.Color) -> bool:
    piece = board.piece_at(square)
    if piece is None or piece.color != color or piece.piece_type != chess.PAWN:
        return False

    file_index = chess.square_file(square)
    rank = chess.square_rank(square)
    step = _pawn_advance_step(color)
    next_rank = rank + step
    while 0 <= next_rank <= 7:
        for adjacent_file in (file_index - 1, file_index, file_index + 1):
            if adjacent_file < 0 or adjacent_file > 7:
                continue
            candidate = chess.square(adjacent_file, next_rank)
            candidate_piece = board.piece_at(candidate)
            if (
                candidate_piece is not None
                and candidate_piece.color != color
                and candidate_piece.piece_type == chess.PAWN
            ):
                return False
        next_rank += step
    return True


def _promotion_path_squares(square: chess.Square, color: chess.Color) -> tuple[chess.Square, ...]:
    path: list[chess.Square] = [square]
    file_index = chess.square_file(square)
    rank = chess.square_rank(square) + _pawn_advance_step(color)
    while 0 <= rank <= 7:
        path.append(chess.square(file_index, rank))
        rank += _pawn_advance_step(color)
    return tuple(path)


def _interference_pv_promotion_gain(
    board_after: chess.Board,
    pawn_square: chess.Square,
    player: chess.Color,
    continuation: tuple[chess.Move, ...],
    max_plies: int = 8,
) -> tuple[int, tuple[chess.Move, ...], chess.Square | None]:
    if not continuation:
        return 0, (), None

    probe = board_after.copy(stack=False)
    tracked_square = pawn_square
    line: list[chess.Move] = []

    for move in continuation[:max_plies]:
        if move not in probe.legal_moves:
            break

        mover = probe.turn
        moving_piece = probe.piece_at(move.from_square)
        captured_piece = _captured_piece_for_move(probe, move)
        line.append(move)

        if (
            mover == player
            and moving_piece is not None
            and moving_piece.piece_type == chess.PAWN
            and move.from_square == tracked_square
        ):
            tracked_square = move.to_square
            if move.promotion is not None:
                promotion_value = PIECE_VALUES_CP.get(move.promotion, PIECE_VALUES_CP[chess.QUEEN])
                return promotion_value - PIECE_VALUES_CP[chess.PAWN], tuple(line), move.to_square

        if captured_piece is not None and move.to_square == tracked_square:
            break

        probe.push(move)

        tracked_piece = probe.piece_at(tracked_square)
        if tracked_piece is None or tracked_piece.color != player or tracked_piece.piece_type != chess.PAWN:
            break

    return 0, tuple(line), None


def _interference_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
    continuation: tuple[chess.Move, ...] = (),
) -> InterferenceContext | None:
    blocking_piece = board_before.piece_at(candidate_move.from_square)
    if blocking_piece is None or blocking_piece.color != player:
        return None

    board_after = board_before.copy()
    board_after.push(candidate_move)
    blocker = board_after.piece_at(candidate_move.to_square)
    if blocker is None or blocker.color != player:
        return None

    target_items: list[tuple[int, InterferenceContext]] = []
    opponent = not player
    for defender_square, defender_piece in board_before.piece_map().items():
        if (
            defender_piece.color != opponent
            or defender_piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
        ):
            continue

        for target_square, target_piece in board_before.piece_map().items():
            if (
                target_piece.color != opponent
                or target_piece.piece_type == chess.KING
                or target_square == defender_square
                or _piece_value_for_tactic(target_piece) < PIECE_VALUES_CP[chess.BISHOP]
            ):
                continue
            if target_square not in board_before.attacks(defender_square):
                continue
            step = _ray_step_between(defender_square, target_square)
            if step is None or not _slider_matches_direction(defender_piece, *step):
                continue
            if _line_has_blocker_between(board_before, defender_square, target_square):
                continue
            if not _square_lies_between(defender_square, candidate_move.to_square, target_square):
                continue
            if target_square in board_after.attacks(defender_square):
                continue

            target_after = board_after.piece_at(target_square)
            if target_after is None or target_after.color != opponent:
                continue
            material_gain = _interference_material_gain(
                board_after,
                target_square,
                player,
                target_after,
            )
            validation_line: tuple[chess.Move, ...] = ()
            if material_gain < MIN_DIRECT_MATERIAL_GAIN_CP:
                material_gain, validation_line = _interference_pv_material_gain(
                    board_after,
                    target_square,
                    player,
                    target_after,
                    continuation,
                )
            if material_gain < MIN_DIRECT_MATERIAL_GAIN_CP:
                continue

            target_items.append(
                (
                    material_gain,
                    InterferenceContext(
                        blocking_piece=blocker,
                        defender_piece=defender_piece,
                        target_piece=target_piece,
                        defender_square=defender_square,
                        blocking_square=candidate_move.to_square,
                        target_square=target_square,
                        material_gain_cp=material_gain,
                        validation_line=validation_line,
                        line_function=f"{chess.piece_name(defender_piece.piece_type)} defended {chess.piece_name(target_piece.piece_type)}",
                        lost_defensive_responsibility=f"{chess.square_name(defender_square)} no longer protects {chess.square_name(target_square)}",
                        consequence_description=f"wins at least {material_gain} cp of material",
                    ),
                )
            )

    for pawn_square, pawn_piece in board_before.piece_map().items():
        if pawn_piece.color != player or pawn_piece.piece_type != chess.PAWN:
            continue
        if not _is_passed_pawn(board_before, pawn_square, player):
            continue

        path_squares = _promotion_path_squares(pawn_square, player)
        for critical_square in path_squares:
            for defender_square, defender_piece in board_before.piece_map().items():
                if (
                    defender_piece.color != opponent
                    or defender_piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
                    or critical_square not in board_before.attacks(defender_square)
                ):
                    continue
                step = _ray_step_between(defender_square, critical_square)
                if step is None or not _slider_matches_direction(defender_piece, *step):
                    continue
                if _line_has_blocker_between(board_before, defender_square, critical_square):
                    continue
                if not _square_lies_between(defender_square, candidate_move.to_square, critical_square):
                    continue
                if critical_square in board_after.attacks(defender_square):
                    continue

                material_gain, validation_line, promotion_square = _interference_pv_promotion_gain(
                    board_after,
                    pawn_square,
                    player,
                    continuation,
                )
                if material_gain < MIN_DIRECT_MATERIAL_GAIN_CP or promotion_square is None:
                    continue

                target_items.append(
                    (
                        material_gain,
                        InterferenceContext(
                            blocking_piece=blocker,
                            defender_piece=defender_piece,
                            target_piece=pawn_piece,
                            defender_square=defender_square,
                            blocking_square=candidate_move.to_square,
                            target_square=critical_square,
                            material_gain_cp=material_gain,
                            validation_line=validation_line,
                            line_function=(
                                f"{chess.piece_name(defender_piece.piece_type)} controlled "
                                f"{chess.square_name(critical_square)} on a passed pawn's promotion path"
                            ),
                            lost_defensive_responsibility=(
                                f"{chess.square_name(defender_square)} no longer controls "
                                f"{chess.square_name(critical_square)} for the passed pawn on "
                                f"{chess.square_name(pawn_square)}"
                            ),
                            consequence_description=(
                                f"passed pawn promotes on {chess.square_name(promotion_square)}"
                            ),
                        ),
                    )
                )

    if not target_items:
        return None
    target_items.sort(key=lambda item: item[0], reverse=True)
    return target_items[0][1]


def _interference_tactic_note(context: InterferenceContext) -> str:
    blocker = chess.piece_name(context.blocking_piece.piece_type)
    defender = chess.piece_name(context.defender_piece.piece_type)
    target = chess.piece_name(context.target_piece.piece_type)
    if context.target_piece.piece_type == chess.PAWN and "promotion path" in context.line_function:
        return f"You missed an interference tactic: your {blocker} could have blocked their {defender}'s control of the promotion path, allowing your passed pawn to promote."
    return f"You missed an interference tactic: your {blocker} could have blocked their {defender}'s line of defense, leaving their {target} vulnerable."


def _interference_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
    continuation: tuple[chess.Move, ...] = (),
) -> tuple[list[str], str | None]:
    best_context = _interference_context(board_before, best_move, player, continuation)
    if best_context is None:
        return [], None

    played_context = _interference_context(board_before, played_move, player)
    if played_context is not None:
        return [], None

    return ["interference"], _interference_tactic_note(best_context)


def _opponent_interference_tactic_note(context: InterferenceContext) -> str:
    blocker = chess.piece_name(context.blocking_piece.piece_type)
    defender = chess.piece_name(context.defender_piece.piece_type)
    target = chess.piece_name(context.target_piece.piece_type)
    if context.target_piece.piece_type == chess.PAWN and "promotion path" in context.line_function:
        return f"Your move allowed an interference tactic: their {blocker} can block your {defender}'s control of the promotion path, allowing their passed pawn to promote."
    return f"Your move allowed an interference tactic: their {blocker} can block your {defender}'s line of defense, leaving your {target} vulnerable."


def _opponent_interference_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
    continuation: tuple[chess.Move, ...] = (),
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _interference_context(board_after_played, opponent_reply, not player, continuation)
    if context is None:
        return [], None

    return ["interference"], _opponent_interference_tactic_note(context)


def _discovered_attack_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
) -> DiscoveredAttackContext | None:
    moved_piece = board_before.piece_at(candidate_move.from_square)
    if moved_piece is None or moved_piece.color != player:
        return None

    board_after = board_before.copy()
    board_after.push(candidate_move)
    target_items: list[tuple[int, DiscoveredAttackContext]] = []

    for slider_square, slider_piece in board_after.piece_map().items():
        if (
            slider_piece.color != player
            or slider_piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
        ):
            continue

        for target_square in board_after.attacks(slider_square):
            target_piece = board_after.piece_at(target_square)
            if (
                target_piece is None
                or target_piece.color == player
                or target_piece.piece_type not in FORK_TARGET_NAMES
            ):
                continue
            step = _ray_step_between(slider_square, target_square)
            if step is None or not _slider_matches_direction(slider_piece, *step):
                continue
            if not _square_lies_between(slider_square, candidate_move.from_square, target_square):
                continue
            if target_square in board_before.attacks(slider_square):
                continue

            is_check = target_piece.piece_type == chess.KING
            moved_piece_attacks_king = False
            if is_check:
                moved_piece_attacks_king = target_square in board_after.attacks(candidate_move.to_square)
            if not is_check and _piece_value_for_tactic(target_piece) < PIECE_VALUES_CP[chess.ROOK]:
                continue
            if (
                not is_check
                and _piece_value_for_tactic(target_piece) - _piece_value_for_tactic(slider_piece)
                < MIN_DIRECT_MATERIAL_GAIN_CP
            ):
                continue

            context = DiscoveredAttackContext(
                moved_piece=moved_piece,
                slider_piece=slider_piece,
                target_piece=target_piece,
                is_double_check=is_check and moved_piece_attacks_king,
            )
            target_items.append((_piece_value_for_tactic(target_piece), context))

    if not target_items:
        return None
    target_items.sort(key=lambda item: item[0], reverse=True)
    return target_items[0][1]


def _discovered_attack_tactic_note(context: DiscoveredAttackContext) -> str:
    moved = chess.piece_name(context.moved_piece.piece_type)
    slider = chess.piece_name(context.slider_piece.piece_type)
    target = chess.piece_name(context.target_piece.piece_type)
    if context.is_double_check:
        return f"You missed a double check: moving your {moved} would have checked while uncovering your {slider}'s check too."
    return f"You missed a discovered attack: moving your {moved} would have uncovered your {slider}'s attack on their {target}."


def _discovered_attack_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _discovered_attack_context(board_before, best_move, player)
    if best_context is None:
        return [], None
    played_context = _discovered_attack_context(board_before, played_move, player)
    if played_context is not None and played_context.is_double_check == best_context.is_double_check:
        return [], None
    if best_context.is_double_check:
        return ["double_check"], _discovered_attack_tactic_note(best_context)
    tags = ["discovered_attack"]
    return tags, _discovered_attack_tactic_note(best_context)


def _opponent_discovered_attack_tactic_note(context: DiscoveredAttackContext) -> str:
    moved = chess.piece_name(context.moved_piece.piece_type)
    slider = chess.piece_name(context.slider_piece.piece_type)
    target = chess.piece_name(context.target_piece.piece_type)
    if context.is_double_check:
        return f"Your move allowed a double check: their {moved} can check while uncovering their {slider}'s check too."
    return f"Your move allowed a discovered attack: their {moved} can move and uncover their {slider}'s attack on your {target}."


def _opponent_discovered_attack_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None
    context = _discovered_attack_context(board_after_played, opponent_reply, not player)
    if context is None:
        return [], None
    if context.is_double_check:
        return ["double_check"], _opponent_discovered_attack_tactic_note(context)
    tags = ["discovered_attack"]
    return tags, _opponent_discovered_attack_tactic_note(context)


def _motif_for_legacy_tag(tag: str) -> str:
    return {
        "missed_fork": "fork",
        "missed_skewer": "skewer",
        "hung_piece": "hanging_piece",
    }.get(tag, tag)


def _candidate_from_legacy_result(
    *,
    tag: str,
    note: str | None,
    interaction: str,
    move: chess.Move,
    board_before: chess.Board,
    board_after: chess.Board,
) -> TacticalCandidate | None:
    if note is None:
        return None

    motif = _motif_for_legacy_tag(tag)
    is_material_motif = motif in {
        "fork",
        "skewer",
        "hanging_piece",
        "pin",
        "removal_of_defender",
        "trapped_piece",
        "interference",
        "overload",
    }
    is_forcing_motif = motif in {"double_check", "discovered_attack", "promotion_tactic"}
    return TacticalCandidate(
        motif=motif,
        note=note,
        interaction=interaction,
        move=move,
        board_before=board_before,
        board_after=board_after,
        confidence=1.0 if motif == "double_check" else 0.85,
        importance=0.65 if interaction in {"missed", "allowed"} else 0.5,
        involved_squares=(move.from_square, move.to_square),
        involved_pieces=tuple(
            piece
            for square in (move.from_square, move.to_square)
            if (piece := board_before.piece_at(square) or board_after.piece_at(square)) is not None
        ),
        material_swing_cp=MIN_DIRECT_MATERIAL_GAIN_CP if is_material_motif else None,
        forced_mate=False,
        wins_piece=is_material_motif,
        creates_major_threat=is_forcing_motif,
        deterministic_reasons=(
            f"{motif} detector found a candidate",
            f"player interaction: {interaction}",
        ),
    )


def _found_tactic_note(motif: str) -> str:
    labels = {
        "fork": "fork",
        "skewer": "skewer",
        "trapped_piece": "trapped-piece tactic",
        "sacrifice": "sacrifice",
        "removal_of_defender": "removal-of-the-defender tactic",
        "discovered_attack": "discovered attack",
        "double_check": "double check",
        "promotion_tactic": "promotion tactic",
        "hanging_piece": "hanging-piece tactic",
        "pin": "pin tactic",
    }
    return f"You found a meaningful {labels.get(motif, motif.replace('_', ' '))}."


def _found_candidate(
    *,
    motif: str,
    move: chess.Move,
    board_before: chess.Board,
    board_after: chess.Board,
    involved_squares: tuple[chess.Square, ...],
    involved_pieces: tuple[chess.Piece, ...],
    material_swing_cp: int | None = None,
    creates_major_threat: bool = False,
    forced_mate: bool = False,
    validation_line: tuple[chess.Move, ...] = (),
    deterministic_reasons: tuple[str, ...] = (),
) -> TacticalCandidate:
    return TacticalCandidate(
        motif=motif,
        note=_found_tactic_note(motif),
        interaction="found",
        move=move,
        board_before=board_before,
        board_after=board_after,
        confidence=0.9,
        importance=0.7 if motif in {"removal_of_defender", "interference", "overload", "sacrifice"} else 0.6,
        involved_squares=involved_squares,
        involved_pieces=involved_pieces,
        material_swing_cp=material_swing_cp,
        forced_mate=forced_mate,
        wins_piece=material_swing_cp is not None and material_swing_cp >= MIN_DIRECT_MATERIAL_GAIN_CP,
        creates_major_threat=creates_major_threat,
        validation_line=validation_line,
        deterministic_reasons=("player move validated as a tactical motif", *deterministic_reasons),
    )


def _interference_candidate(
    *,
    context: InterferenceContext,
    note: str,
    interaction: str,
    move: chess.Move,
    board_before: chess.Board,
    board_after: chess.Board,
) -> TacticalCandidate:
    return TacticalCandidate(
        motif="interference",
        note=note,
        interaction=interaction,
        move=move,
        board_before=board_before,
        board_after=board_after,
        confidence=0.9,
        importance=0.7,
        involved_squares=(
            context.defender_square,
            context.blocking_square,
            context.target_square,
        ),
        involved_pieces=(
            context.blocking_piece,
            context.defender_piece,
            context.target_piece,
        ),
        material_swing_cp=context.material_gain_cp,
        wins_piece=True,
        validation_line=context.validation_line,
        deterministic_reasons=(
            "candidate move newly blocked a sliding defender line",
            f"blocked line: {chess.square_name(context.defender_square)}-{chess.square_name(context.target_square)}",
            f"line function before move: {context.line_function}",
            f"blocking square: {chess.square_name(context.blocking_square)}",
            f"lost defensive responsibility: {context.lost_defensive_responsibility}",
            f"expected tactical consequence: {context.consequence_description}",
            f"validation line: {' '.join(move.uci() for move in context.validation_line) or move.uci()}",
        ),
    )


def _interference_debug_candidate(
    *,
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
    interaction: str,
    continuation: tuple[chess.Move, ...],
) -> TacticalCandidate | None:
    moving_piece = board_before.piece_at(candidate_move.from_square)
    if moving_piece is None or moving_piece.color != player:
        return None

    board_after = board_before.copy(stack=False)
    if candidate_move not in board_after.legal_moves:
        return None
    board_after.push(candidate_move)

    opponent = not player
    for defender_square, defender_piece in board_before.piece_map().items():
        if (
            defender_piece.color != opponent
            or defender_piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
        ):
            continue

        for target_square, target_piece in board_before.piece_map().items():
            if (
                target_piece.color != opponent
                or target_piece.piece_type == chess.KING
                or target_square == defender_square
                or _piece_value_for_tactic(target_piece) < PIECE_VALUES_CP[chess.BISHOP]
            ):
                continue
            if not _square_lies_between(defender_square, candidate_move.to_square, target_square):
                continue

            reasons: list[str] = []
            newly_blocked = False
            if target_square not in board_before.attacks(defender_square):
                reasons.append("sliding line did not defend the target before the move")
            elif _line_has_blocker_between(board_before, defender_square, target_square):
                reasons.append("line was already blocked before the candidate move")
            elif target_square in board_after.attacks(defender_square):
                reasons.append("candidate move did not newly interrupt the defender's line")
            else:
                newly_blocked = True

            target_after = board_after.piece_at(target_square)
            material_gain = (
                _interference_material_gain(board_after, target_square, player, target_after)
                if target_after is not None and target_after.color == opponent
                else 0
            )
            pv_gain, validation_line = (0, ())
            if target_after is not None and target_after.color == opponent:
                pv_gain, validation_line = _interference_pv_material_gain(
                    board_after,
                    target_square,
                    player,
                    target_after,
                    continuation,
                )
            if max(material_gain, pv_gain) < MIN_DIRECT_MATERIAL_GAIN_CP:
                reasons.append("no concrete material consequence found immediately or in the supplied PV")

            if not reasons:
                continue

            return TacticalCandidate(
                motif="interference",
                note="Rejected interference candidate.",
                interaction=interaction,
                move=candidate_move,
                board_before=board_before,
                board_after=board_after,
                confidence=0.2,
                importance=0.0,
                involved_squares=(defender_square, candidate_move.to_square, target_square),
                involved_pieces=(moving_piece, defender_piece, target_piece),
                validation_line=validation_line,
                rejection_reasons=tuple(reasons),
                deterministic_reasons=(
                    f"candidate move: {candidate_move.uci()}",
                    f"blocked line: {chess.square_name(defender_square)}-{chess.square_name(target_square)}",
                    f"line function before move: {chess.piece_name(defender_piece.piece_type)} defended {chess.piece_name(target_piece.piece_type)}",
                    f"newly blocked: {newly_blocked}",
                    f"lost defensive responsibility: {chess.square_name(defender_square)} no longer protects {chess.square_name(target_square)}",
                    f"expected tactical consequence: material gain >= {MIN_DIRECT_MATERIAL_GAIN_CP} cp",
                    f"engine continuation: {' '.join(move.uci() for move in continuation)}",
                ),
            )

    return None


def _overload_candidate(
    *,
    context: OverloadContext,
    note: str,
    interaction: str,
    move: chess.Move,
    board_before: chess.Board,
    board_after: chess.Board,
) -> TacticalCandidate:
    return TacticalCandidate(
        motif="overload",
        note=note,
        interaction=interaction,
        move=move,
        board_before=board_before,
        board_after=board_after,
        confidence=0.88,
        importance=0.72,
        involved_squares=(
            context.defender_square,
            context.first_responsibility.square,
            context.lost_responsibility.square,
        ),
        involved_pieces=(
            context.forcing_piece,
            context.defender_piece,
            context.first_responsibility.piece,
            context.lost_responsibility.piece,
        ),
        material_swing_cp=context.material_gain_cp,
        wins_piece=True,
        validation_line=context.validation_line,
        deterministic_reasons=(
            "defender had multiple important defensive responsibilities",
            f"overloaded defender: {context.defender_piece.symbol()} on {chess.square_name(context.defender_square)}",
            f"first responsibility: {context.first_responsibility.piece.symbol()} on {chess.square_name(context.first_responsibility.square)}",
            f"lost responsibility: {context.lost_responsibility.piece.symbol()} on {chess.square_name(context.lost_responsibility.square)}",
            f"validation line: {' '.join(move.uci() for move in context.validation_line)}",
        ),
    )


def _board_after_candidate_move(board_before: chess.Board, move: chess.Move) -> chess.Board:
    board_after = board_before.copy(stack=False)
    if move in board_after.legal_moves:
        board_after.push(move)
    return board_after


def _legacy_candidate_detector(context: TacticalContext) -> list[TacticalCandidate]:
    candidates: list[TacticalCandidate] = []
    emitted_tags: set[str] = set()

    def add_result(
        next_tags: list[str],
        next_note: str | None,
        *,
        interaction: str,
        move: chess.Move,
        board_before: chess.Board,
        board_after: chess.Board,
    ) -> None:
        for tag in next_tags:
            if _motif_for_legacy_tag(tag) == "skewer" and "pin" in emitted_tags:
                continue
            if tag in emitted_tags:
                continue
            candidate = _candidate_from_legacy_result(
                tag=tag,
                note=next_note,
                interaction=interaction,
                move=move,
                board_before=board_before,
                board_after=board_after,
            )
            if candidate is not None:
                candidates.append(candidate)
                emitted_tags.add(tag)

    best_board_after = context.board_before.copy(stack=False)
    best_board_after.push(context.best_move)

    if context.centipawn_loss < INACCURACY_CP:
        found_fork = _fork_context(context.board_before, context.played_move, context.player)
        if found_fork is not None:
            candidates.append(
                _found_candidate(
                    motif="fork",
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(context.played_move.from_square, context.played_move.to_square),
                    involved_pieces=(found_fork.attacker_piece, *found_fork.target_pieces),
                    material_swing_cp=found_fork.material_gain_cp,
                )
            )
            emitted_tags.add("fork")

        found_skewer = _skewer_context(context.board_before, context.played_move, context.player)
        if found_skewer is not None:
            candidates.append(
                _found_candidate(
                    motif="skewer",
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(
                        context.played_move.from_square,
                        context.played_move.to_square,
                        found_skewer.front_square,
                        found_skewer.back_square,
                    ),
                    involved_pieces=(
                        found_skewer.attacker_piece,
                        found_skewer.front_piece,
                        found_skewer.back_piece,
                    ),
                    material_swing_cp=found_skewer.material_gain_cp,
                )
            )
            emitted_tags.add("skewer")

        found_trapped = _trapped_piece_context(context.board_before, context.played_move, context.player)
        if found_trapped is not None:
            candidates.append(
                _found_candidate(
                    motif="trapped_piece",
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(context.played_move.from_square, context.played_move.to_square),
                    involved_pieces=(found_trapped.attacker_piece, found_trapped.trapped_piece),
                    material_swing_cp=found_trapped.material_gain_cp,
                )
            )
            emitted_tags.add("trapped_piece")

        found_sacrifice = _sacrifice_context(context.board_before, context.played_move, context.player)
        if found_sacrifice is not None:
            candidates.append(
                _found_candidate(
                    motif="sacrifice",
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(context.played_move.from_square, context.played_move.to_square),
                    involved_pieces=(found_sacrifice.sacrificed_piece, found_sacrifice.captured_piece),
                    material_swing_cp=MIN_DIRECT_MATERIAL_GAIN_CP,
                    creates_major_threat=True,
                )
            )
            emitted_tags.add("sacrifice")

        found_removal = _removal_of_defender_context(context.board_before, context.played_move, context.player)
        if found_removal is not None:
            candidates.append(
                _found_candidate(
                    motif="removal_of_defender",
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(context.played_move.from_square, context.played_move.to_square),
                    involved_pieces=(
                        found_removal.attacker_piece,
                        found_removal.defender_piece,
                        found_removal.target_piece,
                    ),
                    material_swing_cp=MIN_DIRECT_MATERIAL_GAIN_CP,
                )
            )
            emitted_tags.add("removal_of_defender")

        found_discovered = _discovered_attack_context(context.board_before, context.played_move, context.player)
        if found_discovered is not None:
            motif = "double_check" if found_discovered.is_double_check else "discovered_attack"
            candidates.append(
                _found_candidate(
                    motif=motif,
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(context.played_move.from_square, context.played_move.to_square),
                    involved_pieces=(
                        found_discovered.moved_piece,
                        found_discovered.slider_piece,
                        found_discovered.target_piece,
                    ),
                    creates_major_threat=True,
                    forced_mate=False,
                )
            )
            emitted_tags.add(motif)

        if context.played_move.promotion is not None:
            promoted = chess.Piece(context.played_move.promotion, context.player)
            candidates.append(
                _found_candidate(
                    motif="promotion_tactic",
                    move=context.played_move,
                    board_before=context.board_before,
                    board_after=context.board_after_played,
                    involved_squares=(context.played_move.from_square, context.played_move.to_square),
                    involved_pieces=(promoted,),
                    material_swing_cp=PIECE_VALUES_CP.get(context.played_move.promotion, 900) - PIECE_VALUES_CP[chess.PAWN],
                )
            )
            emitted_tags.add("promotion_tactic")

    for next_tags, next_note in (
        _promotion_tactical_tags(context.best_move, context.played_move),
        _sacrifice_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
        _removal_of_defender_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
        _discovered_attack_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
        _trapped_piece_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
        _pin_tactical_tags(context.board_before, context.played_move, context.best_move, context.player, context.centipawn_loss),
        _fork_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
        _skewer_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
        _missed_hanging_piece_tactical_tags(context.board_before, context.played_move, context.best_move, context.player),
    ):
        add_result(
            next_tags,
            next_note,
            interaction="missed",
            move=context.best_move,
            board_before=context.board_before,
            board_after=best_board_after,
        )

    best_interference = _interference_context(
        context.board_before,
        context.best_move,
        context.player,
        context.pv[1:],
    )
    played_interference = _interference_context(
        context.board_before,
        context.played_move,
        context.player,
        context.pv[1:],
    )
    if best_interference is not None and played_interference is None:
        candidates.append(
            _interference_candidate(
                context=best_interference,
                note=_interference_tactic_note(best_interference),
                interaction="missed",
                move=context.best_move,
                board_before=context.board_before,
                board_after=best_board_after,
            )
        )
        emitted_tags.add("interference")
    elif best_interference is None:
        debug_candidate = _interference_debug_candidate(
            board_before=context.board_before,
            candidate_move=context.best_move,
            player=context.player,
            interaction="missed",
            continuation=context.pv[1:],
        )
        if debug_candidate is not None:
            candidates.append(debug_candidate)
    elif played_interference is not None and context.centipawn_loss < INACCURACY_CP:
        candidates.append(
            _interference_candidate(
                context=played_interference,
                note=_found_tactic_note("interference"),
                interaction="found",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
            )
        )
        emitted_tags.add("interference")

    best_overload = _overload_context(
        context.board_before,
        context.best_move,
        context.player,
        context.pv[1:],
    )
    played_overload = _overload_context(
        context.board_before,
        context.played_move,
        context.player,
        context.pv[1:] if context.played_move == context.best_move else (),
    )
    if best_overload is not None and played_overload is None:
        candidates.append(
            _overload_candidate(
                context=best_overload,
                note=_overload_tactic_note(best_overload),
                interaction="missed",
                move=context.best_move,
                board_before=context.board_before,
                board_after=best_board_after,
            )
        )
        emitted_tags.add("overload")
    elif played_overload is not None:
        candidates.append(
            _overload_candidate(
                context=played_overload,
                note=_overload_tactic_note(played_overload),
                interaction="found",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
            )
        )
        emitted_tags.add("overload")

    if "promotion_tactic" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_promotion_tactical_tags(context.opponent_reply),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "sacrifice" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_sacrifice_tactical_tags(context.board_after_played, context.opponent_reply, context.player),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "removal_of_defender" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_removal_of_defender_tactical_tags(context.board_after_played, context.opponent_reply, context.player),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "interference" not in emitted_tags:
        opponent_continuation = context.opponent_pv[1:]
        opponent_interference = (
            _interference_context(
                context.board_after_played,
                context.opponent_reply,
                not context.player,
                opponent_continuation,
            )
            if context.opponent_reply is not None
            else None
        )
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        if opponent_interference is not None:
            candidates.append(
                _interference_candidate(
                    context=opponent_interference,
                    note=_opponent_interference_tactic_note(opponent_interference),
                    interaction="allowed",
                    move=context.opponent_reply or context.played_move,
                    board_before=context.board_after_played,
                    board_after=opponent_board_after,
                )
            )
            emitted_tags.add("interference")
        else:
            debug_candidate = (
                _interference_debug_candidate(
                    board_before=context.board_after_played,
                    candidate_move=context.opponent_reply,
                    player=not context.player,
                    interaction="allowed",
                    continuation=opponent_continuation,
                )
                if context.opponent_reply is not None
                else None
            )
            if debug_candidate is not None:
                candidates.append(debug_candidate)
    if "overload" not in emitted_tags:
        opponent_overload = (
            _overload_context(
                context.board_after_played,
                context.opponent_reply,
                not context.player,
                context.opponent_pv[1:],
            )
            if context.opponent_reply is not None
            else None
        )
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        if opponent_overload is not None:
            candidates.append(
                _overload_candidate(
                    context=opponent_overload,
                    note=_opponent_overload_tactic_note(opponent_overload),
                    interaction="allowed",
                    move=context.opponent_reply or context.played_move,
                    board_before=context.board_after_played,
                    board_after=opponent_board_after,
                )
            )
            emitted_tags.add("overload")
    if "discovered_attack" not in emitted_tags and "double_check" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_discovered_attack_tactical_tags(context.board_after_played, context.opponent_reply, context.player),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "trapped_piece" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_trapped_piece_tactical_tags(context.board_after_played, context.opponent_reply, context.player),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "fork" not in emitted_tags and "missed_fork" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_fork_tactical_tags(context.board_after_played, context.opponent_reply, context.player),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "skewer" not in emitted_tags and "missed_skewer" not in emitted_tags:
        opponent_board_after = _board_after_candidate_move(
            context.board_after_played,
            context.opponent_reply or context.played_move,
        )
        add_result(
            *_opponent_skewer_tactical_tags(context.board_after_played, context.opponent_reply, context.player),
            interaction="allowed",
            move=context.opponent_reply or context.played_move,
            board_before=context.board_after_played,
            board_after=opponent_board_after,
        )
    if "hanging_piece" not in emitted_tags and "hung_piece" not in emitted_tags:
        add_result(
            *_own_hanging_piece_tactical_tags(
                context.board_before,
                context.board_after_played,
                context.played_move,
                context.best_move,
                context.player,
            ),
            interaction="allowed",
            move=context.played_move,
            board_before=context.board_before,
            board_after=context.board_after_played,
        )

    return candidates


TACTICAL_DETECTORS = (
    TacticalDetector(motif="legacy_motifs", detect=_legacy_candidate_detector),
)


def _detect_tactical_result(context: TacticalContext) -> TacticalDetectionResult:
    return detect_tactical_events(context, TACTICAL_DETECTORS)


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
    info = _engine_analyse(engine, board, depth)
    player = _chess_color(player_color)
    return _snapshot_from_score(_score_for_player(info["score"], player))


def _snapshot_and_best_move(
    board: chess.Board,
    engine: chess.engine.SimpleEngine,
    depth: int,
    player_color: str,
) -> tuple[EvalSnapshot, chess.Move | None, tuple[chess.Move, ...]]:
    info = _engine_analyse(engine, board, depth)
    player = _chess_color(player_color)
    pv = info.get("pv") or []
    best_move = pv[0] if pv else None
    return _snapshot_from_score(_score_for_player(info["score"], player)), best_move, tuple(pv)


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
        if played.cp < STRONGLY_WINNING_CP:
            return max(0, raw_loss)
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


def _opponent_has_mate_like(played: EvalSnapshot) -> bool:
    return (played.mate is not None and played.mate < 0) or played.cp <= -MATE_LIKE_CP


def _is_back_rank_checkmate(
    board_before: chess.Board,
    mating_move: chess.Move | None,
    mating_color: chess.Color,
) -> bool:
    if mating_move is None or mating_move not in board_before.legal_moves:
        return False

    board_after = board_before.copy()
    board_after.push(mating_move)
    if not board_after.is_checkmate():
        return False

    mated_color = not mating_color
    king_square = board_after.king(mated_color)
    if king_square is None:
        return False

    back_rank = 0 if mated_color == chess.WHITE else 7
    if chess.square_rank(king_square) != back_rank:
        return False

    attacker = board_after.piece_at(mating_move.to_square)
    return (
        attacker is not None
        and attacker.color == mating_color
        and attacker.piece_type in (chess.ROOK, chess.QUEEN)
    )


def _missed_back_rank_mate_note(
    board_before: chess.Board,
    best_move: chess.Move,
    player: chess.Color,
) -> str | None:
    if not _is_back_rank_checkmate(board_before, best_move, player):
        return None
    return "You missed a back-rank checkmate: the opponent's king was trapped on the back rank."


def _allowed_back_rank_mate_note(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> str | None:
    if not _is_back_rank_checkmate(board_after_played, opponent_reply, not player):
        return None
    return "Your move allowed a back-rank checkmate: your king was trapped on the back rank."


def _missed_mate_note(best: EvalSnapshot, played: EvalSnapshot) -> str | None:
    if not _best_is_mate_like(best):
        return None
    if played.cp > MISSED_MATE_SINGLE_DIGIT_PAWN_CP:
        return None
    return "You had mate on the board, but this move let the opponent escape the forced mate."


def _allowed_opponent_mate_note(best: EvalSnapshot, played: EvalSnapshot) -> str | None:
    if _opponent_has_mate_like(best):
        return None
    if not _opponent_has_mate_like(played):
        return None
    return "Your move allowed the opponent to have checkmate."


def _mate_like_centipawn_loss(best: EvalSnapshot, played: EvalSnapshot) -> int | None:
    if _opponent_has_mate_like(played) and not _opponent_has_mate_like(best):
        return MISSED_MATE_BLUNDER_CP
    if not _best_is_mate_like(best):
        return None
    if played.cp <= MISSED_MATE_SINGLE_DIGIT_PAWN_CP:
        return MISSED_MATE_BLUNDER_CP
    if played.cp > MISSED_MATE_SINGLE_DIGIT_PAWN_CP:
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
    with perf_span("analysis.parse_pgn", source="infer_unfinished_result"):
        game, summary = parse_pgn_game(pgn_text)
    if not _should_infer_result(summary):
        return summary.result

    board = _final_board(game)
    known_result = _known_board_result(board)
    if known_result is not None and known_result != "*":
        return known_result

    depth = settings.stockfish_depth
    with perf_span("analysis.stockfish_engine_session", source="infer_unfinished_result"):
        with chess.engine.SimpleEngine.popen_uci(settings.resolved_stockfish_path) as engine:
            final_eval = _snapshot_after_move(board, engine, depth, player_color)
    perf_stat_summary("analysis.stockfish_calls", "stockfish.analyse_ms")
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
) -> tuple[GameSummary, list[MoveIssue], list[MoveHighlight], list[TacticalEvent]]:
    """
    Walk the mainline, compare each played move to Stockfish's best move,
    and record inaccuracies, mistakes, blunders, and rare positive highlights.
    """
    with perf_span("analysis.parse_pgn", source="analyze_game"):
        game, summary = parse_pgn_game(pgn_text)
    board = game.board()
    issues: list[MoveIssue] = []
    highlights: list[MoveHighlight] = []
    all_tactical_events: list[TacticalEvent] = []
    depth = settings.stockfish_depth
    total_ply = 0
    player_moves = 0

    with perf_span("analysis.stockfish_engine_session", stockfish_path=settings.resolved_stockfish_path):
        with chess.engine.SimpleEngine.popen_uci(settings.resolved_stockfish_path) as engine:
            ply = 0
            with perf_span("analysis.move_loop", depth=depth):
                for move in game.mainline_moves():
                    total_ply += 1
                    ply += 1
                    color = _color_name(board)

                    if color != player_color:
                        board.push(move)
                        continue

                    player_moves += 1
                    info = _engine_analyse(engine, board, depth)
                    eval_before = _snapshot_before_move(info, player_color)
                    pv = info.get("pv") or []
                    best_move = pv[0] if pv else move

                    board_played = board.copy()
                    board_played.push(move)
                    eval_after_played, opponent_reply, opponent_pv = _snapshot_and_best_move(
                        board_played, engine, depth, player_color
                    )
                    if best_move == move:
                        eval_after_best = eval_after_played
                    else:
                        board_best = board.copy()
                        board_best.push(best_move)
                        eval_after_best = _snapshot_after_move(board_best, engine, depth, player_color)

                    mate_like_loss = _mate_like_centipawn_loss(eval_after_best, eval_after_played)
                    centipawn_loss = (
                        mate_like_loss
                        if mate_like_loss is not None
                        else _effective_centipawn_loss(eval_after_best, eval_after_played)
                    )
                    category = _classify_loss(centipawn_loss)
                    missed_mate_note = _missed_mate_note(eval_after_best, eval_after_played)
                    allowed_opponent_mate_note = _allowed_opponent_mate_note(
                        eval_after_best,
                        eval_after_played,
                    )
                    player = _chess_color(player_color)
                    missed_back_rank_mate_note = (
                        _missed_back_rank_mate_note(board, best_move, player)
                        if missed_mate_note is not None
                        else None
                    )
                    allowed_back_rank_mate_note = (
                        _allowed_back_rank_mate_note(board_played, opponent_reply, player)
                        if allowed_opponent_mate_note is not None
                        else None
                    )
                    mate_note = (
                        missed_back_rank_mate_note
                        or allowed_back_rank_mate_note
                        or missed_mate_note
                        or allowed_opponent_mate_note
                    )

                    tactical_context = TacticalContext(
                        board_before=board,
                        board_after_played=board_played,
                        played_move=move,
                        best_move=best_move,
                        opponent_reply=opponent_reply,
                        player=player,
                        color_name=color,
                        move_number=_full_move_number(ply),
                        ply=ply,
                        eval_before_cp=eval_before.cp,
                        eval_after_best_cp=eval_after_best.cp,
                        eval_after_played_cp=eval_after_played.cp,
                        centipawn_loss=centipawn_loss,
                        category=category.value if category is not None else "ok",
                        pv=tuple(pv),
                        opponent_pv=opponent_pv,
                    )
                    tactical_started_at = time.perf_counter()
                    try:
                        tactical_result = _detect_tactical_result(tactical_context)
                    finally:
                        record_perf_stat(
                            "tactics.detect_ms",
                            (time.perf_counter() - tactical_started_at) * 1000,
                        )
                    all_tactical_events.extend(tactical_result.events)

                    if category is not None:
                        tactical_tags = tactical_result.tags
                        tactic_notes = tactical_result.notes
                        tactical_events = tactical_result.events
                        if mate_note is not None:
                            tactical_tags = ["checkmate", *tactical_tags]
                            tactic_notes = [mate_note, *tactic_notes]
                            if missed_back_rank_mate_note or allowed_back_rank_mate_note:
                                tactical_tags.insert(1, "back_rank_tactic")

                        deduped_tactical_tags = list(dict.fromkeys(tactical_tags))
                        deduped_tactic_notes = list(dict.fromkeys(tactic_notes))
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
                                tactical_tags=deduped_tactical_tags,
                                missed_mate=mate_note is not None,
                                note=deduped_tactic_notes[0] if deduped_tactic_notes else None,
                                notes=deduped_tactic_notes,
                                tactical_events=tactical_events,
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

    perf_stat_summary(
        "analysis.stockfish_calls",
        "stockfish.analyse_ms",
        total_ply=total_ply,
        player_moves=player_moves,
    )
    perf_stat_summary("analysis.tactical_detection", "tactics.detect_ms", player_moves=player_moves)
    perf_event(
        "analysis.output_counts",
        issues=len(issues),
        highlights=len(highlights),
        tactical_events=len(all_tactical_events),
    )
    return summary, issues, highlights, all_tactical_events


def analyze_pgn_file(
    pgn_bytes: bytes,
    player_color: str,
) -> tuple[GameSummary, list[MoveIssue], list[MoveHighlight], list[TacticalEvent]]:
    text = pgn_bytes.decode("utf-8", errors="replace")
    return analyze_game(text, player_color)
