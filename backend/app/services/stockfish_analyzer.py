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
    material_gain_cp: int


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
class InterferenceContext:
    blocking_piece: chess.Piece
    defender_piece: chess.Piece
    target_piece: chess.Piece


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
) -> tuple[list[str], list[str]]:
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
    if _legal_capture_attackers(board_after, candidate_move.to_square, not player):
        return None

    for file_step, rank_step in RAY_DIRECTIONS:
        if not _slider_matches_direction(attacker, file_step, rank_step):
            continue

        front_piece: chess.Piece | None = None
        square = _square_after_step(candidate_move.to_square, file_step, rank_step)

        while square is not None:
            piece = board_after.piece_at(square)
            if piece is None:
                square = _square_after_step(square, file_step, rank_step)
                continue

            if piece.color == player:
                break

            if front_piece is None:
                if piece.piece_type not in SKEWER_TARGET_NAMES:
                    break
                front_piece = piece
                square = _square_after_step(square, file_step, rank_step)
                continue

            if piece.piece_type in SKEWER_TARGET_NAMES:
                material_gain = _piece_value_for_tactic(piece) - _piece_value_for_tactic(attacker)
                if material_gain < MIN_SKEWER_MATERIAL_GAIN_CP:
                    break
                return SkewerContext(
                    attacker_piece=attacker,
                    front_piece=front_piece,
                    back_piece=piece,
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


def _interference_context(
    board_before: chess.Board,
    candidate_move: chess.Move,
    player: chess.Color,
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
            if not _square_lies_between(defender_square, candidate_move.to_square, target_square):
                continue

            target_after = board_after.piece_at(target_square)
            if target_after is None or target_after.color != opponent:
                continue
            if not _is_hanging_piece(board_after, target_square, opponent):
                continue

            target_items.append(
                (
                    _piece_value_for_tactic(target_piece),
                    InterferenceContext(
                        blocking_piece=blocker,
                        defender_piece=defender_piece,
                        target_piece=target_piece,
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
    return f"You missed an interference tactic: your {blocker} could have blocked their {defender}'s line of defense, leaving their {target} vulnerable."


def _interference_tactical_tags(
    board_before: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    best_context = _interference_context(board_before, best_move, player)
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
    return f"Your move allowed an interference tactic: their {blocker} can block your {defender}'s line of defense, leaving your {target} vulnerable."


def _opponent_interference_tactical_tags(
    board_after_played: chess.Board,
    opponent_reply: chess.Move | None,
    player: chess.Color,
) -> tuple[list[str], str | None]:
    if opponent_reply is None:
        return [], None

    context = _interference_context(board_after_played, opponent_reply, not player)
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


def _tactical_tags_and_note(
    board_before: chess.Board,
    board_after_played: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    opponent_reply: chess.Move | None,
    player: chess.Color,
    centipawn_loss: int,
) -> tuple[list[str], list[str]]:
    tags: list[str] = []
    notes: list[str] = []

    def add_result(next_tags: list[str], next_note: str | None) -> None:
        for tag in next_tags:
            if tag not in tags:
                tags.append(tag)
        if next_note is not None and next_note not in notes:
            notes.append(next_note)

    for next_tags, next_note in (
        _promotion_tactical_tags(best_move, played_move),
        _sacrifice_tactical_tags(board_before, played_move, best_move, player),
        _removal_of_defender_tactical_tags(board_before, played_move, best_move, player),
        _interference_tactical_tags(board_before, played_move, best_move, player),
        _discovered_attack_tactical_tags(board_before, played_move, best_move, player),
        _trapped_piece_tactical_tags(board_before, played_move, best_move, player),
        _pin_tactical_tags(board_before, played_move, best_move, player, centipawn_loss),
        _fork_tactical_tags(board_before, played_move, best_move, player),
        _skewer_tactical_tags(board_before, played_move, best_move, player),
        _missed_hanging_piece_tactical_tags(board_before, played_move, best_move, player),
    ):
        add_result(next_tags, next_note)

    if "promotion_tactic" not in tags:
        add_result(*_opponent_promotion_tactical_tags(opponent_reply))
    if "sacrifice" not in tags:
        add_result(*_opponent_sacrifice_tactical_tags(board_after_played, opponent_reply, player))
    if "removal_of_defender" not in tags:
        add_result(*_opponent_removal_of_defender_tactical_tags(board_after_played, opponent_reply, player))
    if "interference" not in tags:
        add_result(*_opponent_interference_tactical_tags(board_after_played, opponent_reply, player))
    if "discovered_attack" not in tags:
        add_result(*_opponent_discovered_attack_tactical_tags(board_after_played, opponent_reply, player))
    if "trapped_piece" not in tags:
        add_result(*_opponent_trapped_piece_tactical_tags(board_after_played, opponent_reply, player))
    if "fork" not in tags:
        add_result(*_opponent_fork_tactical_tags(board_after_played, opponent_reply, player))
    if "skewer" not in tags:
        add_result(*_opponent_skewer_tactical_tags(board_after_played, opponent_reply, player))
    if "hanging_piece" not in tags:
        add_result(*_own_hanging_piece_tactical_tags(board_before, board_after_played, played_move, best_move, player))

    return tags, notes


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


def _snapshot_and_best_move(
    board: chess.Board,
    engine: chess.engine.SimpleEngine,
    depth: int,
    player_color: str,
) -> tuple[EvalSnapshot, chess.Move | None]:
    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    player = _chess_color(player_color)
    pv = info.get("pv") or []
    best_move = pv[0] if pv else None
    return _snapshot_from_score(_score_for_player(info["score"], player)), best_move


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
            if best_move == move:
                board.push(move)
                continue

            board_best = board.copy()
            board_best.push(best_move)
            eval_after_best = _snapshot_after_move(board_best, engine, depth, player_color)

            board_played = board.copy()
            board_played.push(move)
            eval_after_played, opponent_reply = _snapshot_and_best_move(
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

            if category is not None:
                tactical_tags, tactic_notes = _tactical_tags_and_note(
                    board_before=board,
                    board_after_played=board_played,
                    played_move=move,
                    best_move=best_move,
                    opponent_reply=opponent_reply,
                    player=player,
                    centipawn_loss=centipawn_loss,
                )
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
