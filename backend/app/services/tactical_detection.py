from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable, Literal

import chess

from app.models.schemas import (
    TacticalConsequence,
    TacticalEvent,
    TacticalEvidence,
    TacticalRelevance,
)

PlayerInteraction = Literal["missed", "allowed", "found", "defended"]


@dataclass(frozen=True)
class TacticalContext:
    board_before: chess.Board
    board_after_played: chess.Board
    played_move: chess.Move
    best_move: chess.Move
    opponent_reply: chess.Move | None
    player: chess.Color
    color_name: str
    move_number: int
    ply: int
    eval_before_cp: int
    eval_after_best_cp: int
    eval_after_played_cp: int
    centipawn_loss: int
    category: str
    pv: tuple[chess.Move, ...] = ()
    opponent_pv: tuple[chess.Move, ...] = ()

    @property
    def evaluation_swing(self) -> int:
        return self.eval_after_best_cp - self.eval_after_played_cp


@dataclass(frozen=True)
class TacticalCandidate:
    motif: str
    note: str
    interaction: PlayerInteraction
    move: chess.Move
    board_before: chess.Board
    board_after: chess.Board
    confidence: float = 0.85
    importance: float = 0.5
    involved_squares: tuple[chess.Square, ...] = ()
    involved_pieces: tuple[chess.Piece, ...] = ()
    material_swing_cp: int | None = None
    forced_mate: bool = False
    wins_piece: bool = False
    creates_major_threat: bool = False
    validation_line: tuple[chess.Move, ...] = ()
    deterministic_reasons: tuple[str, ...] = ()
    rejection_reasons: tuple[str, ...] = ()
    supporting_motifs: tuple[str, ...] = ()


@dataclass(frozen=True)
class TacticalDetector:
    motif: str
    detect: Callable[[TacticalContext], Iterable[TacticalCandidate]]


@dataclass(frozen=True)
class TacticalDetectionResult:
    events: list[TacticalEvent]
    debug_candidates: list[dict] = field(default_factory=list)

    @property
    def tags(self) -> list[str]:
        tags: list[str] = []
        for event in self.events:
            legacy_tag = event.legacy_tag or _legacy_tag(event.motif, event.player_interaction)
            if legacy_tag not in tags:
                tags.append(legacy_tag)
        return tags

    @property
    def notes(self) -> list[str]:
        notes: list[str] = []
        for event in self.events:
            if event.note and event.note not in notes:
                notes.append(event.note)
        return notes


def detect_tactical_events(
    context: TacticalContext,
    detectors: Iterable[TacticalDetector],
    *,
    debug: bool = False,
) -> TacticalDetectionResult:
    candidates: list[TacticalCandidate] = []
    debug_candidates: list[dict] = []

    for detector in detectors:
        for candidate in detector.detect(context):
            candidates.append(candidate)

    events: list[TacticalEvent] = []
    for candidate in candidates:
        event, rejection_reasons = _validate_candidate(candidate, context)
        if debug:
            debug_candidates.append(
                _candidate_debug(candidate, accepted=event is not None, rejection_reasons=rejection_reasons)
            )
        if event is not None:
            events.append(event)

    return TacticalDetectionResult(
        events=_dedupe_events(events),
        debug_candidates=debug_candidates,
    )


def _validate_candidate(
    candidate: TacticalCandidate,
    context: TacticalContext,
) -> tuple[TacticalEvent | None, list[str]]:
    reasons = list(candidate.rejection_reasons)
    if not candidate.note:
        reasons.append("candidate did not provide a coaching note")

    meaningful_consequence = (
        candidate.forced_mate
        or candidate.wins_piece
        or candidate.creates_major_threat
        or (candidate.material_swing_cp is not None and candidate.material_swing_cp >= 100)
        or context.centipawn_loss >= 100
    )
    if not meaningful_consequence:
        reasons.append("candidate did not show a meaningful tactical consequence")

    if candidate.interaction in ("missed", "allowed") and context.centipawn_loss < 50:
        reasons.append("move outcome was too small for a player-facing mistake event")

    if reasons:
        return None, reasons

    importance = _score_importance(candidate, context)
    confidence = max(0.0, min(candidate.confidence, 1.0))
    is_primary = importance >= 0.55
    legacy_tag = _legacy_tag(candidate.motif, candidate.interaction)

    event = TacticalEvent(
        motif=candidate.motif,
        player_interaction=candidate.interaction,
        legacy_tag=legacy_tag,
        move=candidate.board_before.san(candidate.move)
        if candidate.move in candidate.board_before.legal_moves
        else candidate.move.uci(),
        move_number=context.move_number,
        ply=context.ply,
        color=context.color_name,
        position_before=context.board_before.fen(),
        position_after=candidate.board_after.fen(),
        involved_squares=[chess.square_name(square) for square in candidate.involved_squares],
        involved_pieces=[piece.symbol() for piece in candidate.involved_pieces],
        consequence=TacticalConsequence(
            material_swing_cp=candidate.material_swing_cp,
            evaluation_swing_cp=context.evaluation_swing,
            eval_after_move_cp=context.eval_after_played_cp
            if candidate.interaction in ("found", "allowed")
            else context.eval_after_best_cp,
            forced_mate=candidate.forced_mate,
            wins_piece=candidate.wins_piece,
            creates_major_threat=candidate.creates_major_threat,
        ),
        evidence=TacticalEvidence(
            best_move=context.board_before.san(context.best_move),
            engine_line=_san_line(context.board_before, context.pv),
            validation_line=_san_line(candidate.board_after, candidate.validation_line),
            deterministic_reasons=list(candidate.deterministic_reasons),
        ),
        relevance=TacticalRelevance(
            confidence=confidence,
            importance=importance,
            coaching_relevance=max(importance, 0.65 if context.category == "blunder" else 0.5),
            is_primary_idea=is_primary,
        ),
        note=candidate.note,
        supporting_motifs=list(candidate.supporting_motifs),
    )
    return event, []


def _san_line(board: chess.Board, moves: tuple[chess.Move, ...]) -> list[str]:
    probe = board.copy(stack=False)
    san_moves: list[str] = []
    for move in moves:
        if move not in probe.legal_moves:
            break
        san_moves.append(probe.san(move))
        probe.push(move)
    return san_moves


def _score_importance(candidate: TacticalCandidate, context: TacticalContext) -> float:
    importance = candidate.importance
    if context.centipawn_loss >= 200:
        importance += 0.25
    elif context.centipawn_loss >= 100:
        importance += 0.15
    if candidate.forced_mate:
        importance += 0.25
    if candidate.material_swing_cp is not None:
        importance += min(candidate.material_swing_cp / 1000, 0.25)
    if candidate.interaction == "allowed":
        importance += 0.05
    return max(0.0, min(importance, 1.0))


def _dedupe_events(events: list[TacticalEvent]) -> list[TacticalEvent]:
    primary_by_key: dict[tuple, TacticalEvent] = {}

    def priority(event: TacticalEvent) -> tuple[int, float]:
        motif_priority = {
            "pin": 3,
            "skewer": 2,
        }.get(event.motif, 1)
        return motif_priority, event.relevance.importance

    for event in sorted(events, key=priority, reverse=True):
        key = (
            event.player_interaction,
            tuple(sorted(event.involved_squares)),
            event.consequence.material_swing_cp,
            event.consequence.forced_mate,
        )
        existing = primary_by_key.get(key)
        if existing is None:
            primary_by_key[key] = event
            continue

        if event.motif not in existing.supporting_motifs:
            existing.supporting_motifs.append(event.motif)

    return list(primary_by_key.values())


def _legacy_tag(motif: str, interaction: PlayerInteraction) -> str:
    if motif == "fork" and interaction == "allowed":
        return "missed_fork"
    if motif == "skewer" and interaction == "allowed":
        return "missed_skewer"
    if motif == "hanging_piece" and interaction == "allowed":
        return "hung_piece"
    return motif


def _candidate_debug(
    candidate: TacticalCandidate,
    *,
    accepted: bool,
    rejection_reasons: list[str],
) -> dict:
    return {
        "motif": candidate.motif,
        "candidateDetected": True,
        "accepted": accepted,
        "playerInteraction": candidate.interaction,
        "move": candidate.move.uci(),
        "rejectionReasons": rejection_reasons,
        "deterministicReasons": list(candidate.deterministic_reasons),
    }
