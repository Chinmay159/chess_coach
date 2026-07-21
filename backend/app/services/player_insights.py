from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from app.db.repository import StoredGame
from app.models.insight_schemas import PlayerInsight, PlayerInsightEvidence
from app.models.profile_schemas import GamePhase
from app.models.schemas import MistakeCategory, TacticalEvent
from app.services.conversion import calculate_winning_position_conversion

MIN_ESTABLISHED_WEAKNESS_COUNT = 4
MIN_ESTABLISHED_STRENGTH_COUNT = 5
MIN_ESTABLISHED_GAMES = 3
MIN_ESTABLISHED_STRENGTH_OPPORTUNITIES = 5
MIN_EMERGING_COUNT = 2
MIN_EMERGING_NEGATIVE_COUNT = 3
MIN_NEGATIVE_SEVERITY_CP = 450
MIN_HIGH_CONFIDENCE = 0.75
MIN_TREND_GAMES = 12
MIN_TREND_EARLIER_EVENTS = 2
MIN_TREND_RECENT_EVENTS = 2
RECENT_GAME_WINDOW = 8
OPENING_MAX_MOVE = 10
MIDDLEGAME_MAX_MOVE = 40

MOTIF_LABELS = {
    "checkmate": "Mate Threats",
    "fork": "Forks",
    "pin": "Pins",
    "skewer": "Skewers",
    "hanging_piece": "Loose Pieces",
    "back_rank_tactic": "Back-Rank Tactics",
    "promotion_tactic": "Promotion Tactics",
    "sacrifice": "Sacrifices",
    "removal_of_defender": "Removing the Defender",
    "interference": "Interference",
    "overload": "Overloaded Defenders",
    "discovered_attack": "Discovered Attacks",
    "double_check": "Double Checks",
    "trapped_piece": "Trapped Pieces",
}

WEAKNESS_RECOMMENDATIONS = {
    "fork": "Before committing to a move, scan whether any enemy move attacks two valuable targets.",
    "hanging_piece": "Count attackers and defenders on every loose queen, rook, and minor piece before moving.",
    "removal_of_defender": "Ask what each defender protects before capturing, recapturing, or moving it away.",
    "interference": "When a rook, bishop, or queen defends something important, check whether its line can be blocked.",
    "overload": "Look for defenders with two jobs and calculate forcing moves against one responsibility.",
    "sacrifice": "When material is offered, calculate the forcing follow-up before accepting or rejecting it.",
    "trapped_piece": "Before advancing a piece, confirm it has at least one safe retreat square after it is attacked.",
    "pin": "Check what sits behind every pinned piece before moving it or relying on it as a defender.",
    "skewer": "Avoid lining up king, queen, and rooks on open files or diagonals.",
    "checkmate": "Start sharp positions by listing checks, escape squares, and required king defenders.",
    "promotion_tactic": "In endgames, track passed pawns, advance squares, and promotion squares before quiet moves.",
}

STRENGTH_RECOMMENDATIONS = {
    "fork": "Keep using your two-target scan before choosing forcing moves.",
    "pin": "Keep looking down files and diagonals for pieces tied to higher-value targets.",
    "sacrifice": "Keep validating sacrifices through forcing continuations, not just material count.",
    "interference": "Keep tracking line defenders and candidate blocker squares.",
    "overload": "Keep testing whether one defender is doing too many jobs.",
    "removal_of_defender": "Keep asking which target becomes loose after a defender is removed.",
}


def _phase_for_move(move_number: int) -> GamePhase:
    if move_number <= OPENING_MAX_MOVE:
        return GamePhase.OPENING
    if move_number <= MIDDLEGAME_MAX_MOVE:
        return GamePhase.MIDDLEGAME
    return GamePhase.ENDGAME


def _player_move_count(pgn_text: str, player_color: str) -> int:
    import io

    import chess.pgn

    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        return 0
    ply_count = len(list(game.mainline_moves()))
    if player_color == "white":
        return (ply_count + 1) // 2
    return ply_count // 2


@dataclass
class InsightCandidate:
    kind: str
    category: str
    key: str
    title: str
    count: int
    games_affected: int
    total_games: int
    total_player_moves: int
    severity_cp: int = 0
    phase: GamePhase | None = None
    recent_count: int = 0
    earlier_count: int = 0
    pattern: str = ""
    evidence: str = ""
    interpretation: str = ""
    recommendation: str = ""
    opportunity_count: int = 0
    detection_confidence: float = 0.0
    maturity: str = "established"


def _motif_label(motif: str) -> str:
    return MOTIF_LABELS.get(motif, motif.replace("_", " ").title())


def _interaction_title(motif: str, interaction: str) -> str:
    label = _motif_label(motif)
    if interaction == "found":
        return label
    if interaction == "missed":
        return f"{label} Recognition"
    if motif in {"fork", "sacrifice", "pin", "skewer", "discovered_attack", "double_check"}:
        return f"{label.removesuffix('s')} Defense"
    return f"{label} Defense"


def _lower_label(motif: str) -> str:
    return _motif_label(motif).lower()


def _avg_confidence(total: float, count: int) -> float:
    if count <= 0:
        return 0.0
    return round(total / count, 2)


def _interaction_evidence_text(*, found: int, missed: int, allowed: int, games: int) -> str:
    parts = []
    if found:
        parts.append(f"found {found}")
    if missed:
        parts.append(f"missed {missed}")
    if allowed:
        parts.append(f"allowed {allowed}")
    return f"You {' and '.join(parts)} across {games} game{'' if games == 1 else 's'}."


def _positive_pattern(motif: str, found: int, opportunity_count: int) -> str:
    label = _lower_label(motif)
    if opportunity_count and found / opportunity_count >= 0.85:
        return f"You consistently spot {label} when they arise."
    return f"You are finding {label} more often than you miss or allow them."


def _negative_pattern(motif: str, missed: int, allowed: int) -> str:
    label = _lower_label(motif)
    if missed > allowed:
        return f"You are overlooking {label} opportunities."
    if allowed > missed:
        return f"You are allowing opponents to create {label}."
    return f"Your {label} results are mixed between missed chances and allowed tactics."


def _mixed_interpretation(motif: str, found: int, missed: int, allowed: int) -> str:
    label = _lower_label(motif)
    if found > missed + allowed:
        return f"The balance is positive: you are seeing {label} more often than they hurt you."
    if missed > allowed:
        return f"Most of the negative evidence is missed opportunity, so this points more to recognition and calculation than defense."
    if allowed > missed:
        return f"Most of the negative evidence comes after your moves, so this points more to defensive scanning."
    return f"The evidence is balanced, so this should be tracked without treating it as an established {label} weakness."


def _recommendation_for_balance(motif: str, missed: int, allowed: int, found: int = 0) -> str:
    if found > missed + allowed:
        return STRENGTH_RECOMMENDATIONS.get(
            motif,
            f"Keep using the calculation habit that helps you spot {_lower_label(motif)}.",
        )
    if missed > allowed:
        return WEAKNESS_RECOMMENDATIONS.get(
            motif,
            f"Add {_motif_label(motif)} to your candidate-move scan.",
        )
    if allowed > missed:
        return WEAKNESS_RECOMMENDATIONS.get(
            motif,
            f"Before moving, check whether the opponent can create {_lower_label(motif)}.",
        )
    return f"Review the affected positions and compare what made the successful {_lower_label(motif)} different from the missed or allowed ones."


def _event_severity(event: TacticalEvent) -> int:
    values = [
        abs(event.consequence.material_swing_cp or 0),
        abs(event.consequence.evaluation_swing_cp or 0),
    ]
    if event.consequence.forced_mate:
        values.append(900)
    if event.consequence.wins_piece:
        values.append(300)
    if event.consequence.creates_major_threat:
        values.append(180)
    return max(values)


def _trend(earlier: int, recent: int, total_games: int) -> str:
    if (
        total_games < MIN_TREND_GAMES
        or earlier < MIN_TREND_EARLIER_EVENTS
        or recent < MIN_TREND_RECENT_EVENTS
    ):
        return "insufficient_data"
    if recent >= earlier + 2:
        return "worsening"
    if earlier >= recent + 2:
        return "improving"
    return "stable"


def _confidence(
    count: int,
    games_affected: int,
    total_games: int,
    detection_confidence: float = 0.0,
) -> float:
    if count <= 0 or total_games <= 0:
        return 0.0
    sample = min(1.0, count / 8)
    spread = min(1.0, games_affected / max(3, min(total_games, 8)))
    event_confidence = max(0.0, min(detection_confidence, 1.0))
    if event_confidence <= 0:
        return round((0.6 * sample) + (0.4 * spread), 2)
    return round((0.45 * sample) + (0.3 * spread) + (0.25 * event_confidence), 2)


def _score(candidate: InsightCandidate) -> float:
    recurrence = min(candidate.count / 8, 1.0)
    spread = min(candidate.games_affected / max(3, min(candidate.total_games, 8)), 1.0)
    severity = min(candidate.severity_cp / 600, 1.0)
    opportunity = min(candidate.count / max(candidate.opportunity_count, candidate.count, 1), 1.0)
    detection = max(0.0, min(candidate.detection_confidence, 1.0))
    recent = 0.1 if candidate.recent_count > candidate.earlier_count and candidate.earlier_count > 0 else 0.0
    return round((0.25 * recurrence) + (0.2 * spread) + (0.2 * severity) + (0.15 * opportunity) + (0.1 * detection) + recent, 3)


def _sample_warning(candidate: InsightCandidate) -> str | None:
    if candidate.maturity == "emerging":
        return "Emerging signal. More games are needed before treating this as established."
    if candidate.total_games < 5:
        return "Early signal from a small game sample."
    if candidate.games_affected < MIN_ESTABLISHED_GAMES:
        return "Seen in one game so far; treat as tentative."
    return None


def _is_established(candidate: InsightCandidate) -> bool:
    if candidate.games_affected < MIN_ESTABLISHED_GAMES:
        return False
    if candidate.kind == "strength":
        if candidate.opportunity_count < MIN_ESTABLISHED_STRENGTH_OPPORTUNITIES:
            return False
        opportunity_success = candidate.count / max(candidate.opportunity_count, 1)
        return candidate.count >= MIN_ESTABLISHED_STRENGTH_COUNT and _confidence(
            candidate.count,
            candidate.games_affected,
            candidate.total_games,
            candidate.detection_confidence,
        ) >= 0.65 and opportunity_success >= 0.7
    return candidate.count >= MIN_ESTABLISHED_WEAKNESS_COUNT and (
        _confidence(
            candidate.count,
            candidate.games_affected,
            candidate.total_games,
            candidate.detection_confidence,
        ) >= 0.6
        or candidate.severity_cp >= MIN_NEGATIVE_SEVERITY_CP * candidate.count
    )


def _to_insight(candidate: InsightCandidate) -> PlayerInsight:
    trend = _trend(candidate.earlier_count, candidate.recent_count, candidate.total_games)
    return PlayerInsight(
        kind=candidate.kind,
        category=candidate.category,
        key=candidate.key,
        title=candidate.title,
        pattern=candidate.pattern,
        evidence=candidate.evidence,
        interpretation=candidate.interpretation,
        recommendation=candidate.recommendation,
        confidence=_confidence(
            candidate.count,
            candidate.games_affected,
            candidate.total_games,
            candidate.detection_confidence,
        ),
        score=_score(candidate),
        trend=trend,
        maturity=candidate.maturity,
        evidence_details=PlayerInsightEvidence(
            count=candidate.count,
            games_affected=candidate.games_affected,
            total_games=candidate.total_games,
            total_player_moves=candidate.total_player_moves,
            severity_cp=candidate.severity_cp,
            phase=candidate.phase.value if candidate.phase else None,
            recent_count=candidate.recent_count,
            earlier_count=candidate.earlier_count,
            sample_warning=_sample_warning(candidate),
        ),
    )


def build_player_insights(games: list[StoredGame]) -> tuple[list[PlayerInsight], list[PlayerInsight], list[PlayerInsight]]:
    if not games:
        return [], [], []

    ordered_games = sorted(games, key=lambda game: game.created_at)
    total_games = len(ordered_games)
    recent_ids = {game.id for game in ordered_games[-RECENT_GAME_WINDOW:]}
    earlier_ids = {game.id for game in ordered_games[:-RECENT_GAME_WINDOW]}
    total_player_moves = sum(_player_move_count(game.pgn_text, game.player_color) for game in ordered_games) or 1
    interaction_counts: Counter[tuple[str, str]] = Counter()
    interaction_games: dict[tuple[str, str], set[int]] = defaultdict(set)
    interaction_severity: Counter[tuple[str, str]] = Counter()
    interaction_detection_confidence: Counter[tuple[str, str]] = Counter()
    interaction_phase_counts: Counter[tuple[str, str, GamePhase]] = Counter()
    recent_counts: Counter[tuple[str, str]] = Counter()
    earlier_counts: Counter[tuple[str, str]] = Counter()

    for game in ordered_games:
        for event in game.tactical_events:
            key = (event.motif, event.player_interaction)
            interaction_counts[key] += 1
            interaction_games[key].add(game.id)
            interaction_severity[key] += _event_severity(event)
            interaction_detection_confidence[key] += event.relevance.confidence
            interaction_phase_counts[(event.motif, event.player_interaction, _phase_for_move(event.move_number))] += 1
            if game.id in recent_ids:
                recent_counts[key] += 1
            elif game.id in earlier_ids:
                earlier_counts[key] += 1

    issue_phase_counts: Counter[GamePhase] = Counter()
    issue_phase_severity: Counter[GamePhase] = Counter()
    severe_issue_count = 0
    for game in ordered_games:
        for issue in game.issues:
            if issue.category in (MistakeCategory.MISTAKE, MistakeCategory.BLUNDER):
                severe_issue_count += 1
                phase = _phase_for_move(issue.move_number)
                issue_phase_counts[phase] += 1
                issue_phase_severity[phase] += issue.centipawn_loss

    weakness_candidates: list[InsightCandidate] = []
    strength_candidates: list[InsightCandidate] = []
    emerging_candidates: list[InsightCandidate] = []

    for motif in sorted({motif for motif, _interaction in interaction_counts}):
        missed = interaction_counts[(motif, "missed")]
        allowed = interaction_counts[(motif, "allowed")]
        found = interaction_counts[(motif, "found")]
        negative_count = missed + allowed
        negative_games = interaction_games[(motif, "missed")] | interaction_games[(motif, "allowed")]
        negative_severity = interaction_severity[(motif, "missed")] + interaction_severity[(motif, "allowed")]
        negative_confidence = _avg_confidence(
            interaction_detection_confidence[(motif, "missed")]
            + interaction_detection_confidence[(motif, "allowed")],
            negative_count,
        )
        found_confidence = _avg_confidence(interaction_detection_confidence[(motif, "found")], found)
        recent_negative = recent_counts[(motif, "missed")] + recent_counts[(motif, "allowed")]
        earlier_negative = earlier_counts[(motif, "missed")] + earlier_counts[(motif, "allowed")]
        opportunity_count = found + missed + allowed

        negative_outweighs_positive = negative_count >= max(found + 2, found * 2)
        unusually_severe = negative_count > 0 and negative_severity >= MIN_NEGATIVE_SEVERITY_CP * negative_count
        should_surface_negative = (
            negative_count >= MIN_EMERGING_NEGATIVE_COUNT
            and len(negative_games) >= 2
            and (negative_outweighs_positive or unusually_severe)
            and negative_confidence >= 0.65
        )

        if should_surface_negative:
            phase = None
            phase_counts = Counter({
                phase_key: count
                for (m, interaction, phase_key), count in interaction_phase_counts.items()
                if m == motif and interaction in {"missed", "allowed"}
            })
            if phase_counts:
                phase = phase_counts.most_common(1)[0][0]
            interaction_text = []
            if missed:
                interaction_text.append(f"missed {missed}")
            if allowed:
                interaction_text.append(f"allowed {allowed}")
            interaction = "missed" if missed > allowed else "allowed"
            label = _lower_label(motif)
            category = "attacking" if missed > allowed else "defensive" if allowed > missed else "mixed"
            title = _interaction_title(motif, interaction)
            candidate = InsightCandidate(
                    kind="weakness",
                    category=category,
                    key=f"{motif}_negative",
                    title=title,
                    count=negative_count,
                    games_affected=len(negative_games),
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=negative_severity,
                    phase=phase,
                    recent_count=recent_negative,
                    earlier_count=earlier_negative,
                    opportunity_count=opportunity_count,
                    detection_confidence=negative_confidence,
                    pattern=_negative_pattern(motif, missed, allowed),
                    evidence=_interaction_evidence_text(
                        found=0,
                        missed=missed,
                        allowed=allowed,
                        games=len(negative_games),
                    ),
                    interpretation=_mixed_interpretation(motif, found, missed, allowed),
                    recommendation=_recommendation_for_balance(motif, missed, allowed),
                )
            if _is_established(candidate):
                weakness_candidates.append(candidate)
            else:
                candidate.maturity = "emerging"
                candidate.kind = "emerging"
                emerging_candidates.append(candidate)

        found_games = interaction_games[(motif, "found")]
        positive_outweighs_negative = found >= max(negative_count + 2, negative_count * 2)
        if (
            found >= MIN_EMERGING_COUNT
            and positive_outweighs_negative
            and len(found_games) >= 2
            and found_confidence >= 0.65
        ):
            label = _lower_label(motif)
            title = _interaction_title(motif, "found")
            candidate = InsightCandidate(
                    kind="strength",
                    category="tactical",
                    key=f"{motif}_found",
                    title=title,
                    count=found,
                    games_affected=len(found_games),
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=interaction_severity[(motif, "found")],
                    recent_count=recent_counts[(motif, "found")],
                    earlier_count=earlier_counts[(motif, "found")],
                    opportunity_count=opportunity_count,
                    detection_confidence=found_confidence,
                    pattern=_positive_pattern(motif, found, opportunity_count),
                    evidence=_interaction_evidence_text(
                        found=found,
                        missed=missed,
                        allowed=allowed,
                        games=len(found_games | negative_games),
                    ),
                    interpretation=_mixed_interpretation(motif, found, missed, allowed),
                    recommendation=_recommendation_for_balance(motif, missed, allowed, found),
                )
            if _is_established(candidate):
                strength_candidates.append(candidate)
            else:
                candidate.maturity = "emerging"
                candidate.kind = "emerging"
                emerging_candidates.append(candidate)

    if severe_issue_count >= 3 and issue_phase_counts:
        phase, count = issue_phase_counts.most_common(1)[0]
        if count / severe_issue_count >= 0.45:
            candidate = InsightCandidate(
                    kind="weakness",
                    category="phase",
                    key=f"{phase.value}_loss_cluster",
                    title=f"{phase.value.title()} Error Cluster",
                    count=count,
                    games_affected=sum(
                        1
                        for game in ordered_games
                        if any(
                            issue.category in (MistakeCategory.MISTAKE, MistakeCategory.BLUNDER)
                            and _phase_for_move(issue.move_number) == phase
                            for issue in game.issues
                        )
                    ),
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=issue_phase_severity[phase],
                    phase=phase,
                    pattern=f"Serious errors cluster in the {phase.value}.",
                    evidence=f"{count} of {severe_issue_count} serious mistakes or blunders happened in the {phase.value}.",
                    interpretation="This points to a recurring game-phase cause rather than one isolated motif.",
                    recommendation=(
                        "Review opening plans and development triggers before move 10."
                        if phase == GamePhase.OPENING
                        else "Use a candidate-move checklist before tactical middlegame decisions."
                        if phase == GamePhase.MIDDLEGAME
                        else "Slow down pawn races, king activity, and conversion decisions in simplified positions."
                    ),
                )
            if _is_established(candidate):
                weakness_candidates.append(candidate)
            else:
                candidate.maturity = "emerging"
                candidate.kind = "emerging"
                emerging_candidates.append(candidate)

    conversion = calculate_winning_position_conversion(ordered_games)
    games_with_peak = conversion.eligible_games
    conversion_failures = conversion.failed_games
    conversion_rate = conversion.rate
    if games_with_peak >= 2:
        if (
            conversion_failures >= MIN_EMERGING_NEGATIVE_COUNT
            or (
                conversion_failures >= MIN_EMERGING_COUNT
                and conversion_rate is not None
                and conversion_rate < 0.75
            )
        ):
            candidate = InsightCandidate(
                    kind="weakness",
                    category="conversion",
                    key="conversion_failures",
                    title="Converting Advantages",
                    count=conversion_failures,
                    games_affected=conversion_failures,
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=300 * conversion_failures,
                    pattern="Winning positions are not always being converted.",
                    evidence=f"You reached clearly winning positions in {games_with_peak} games and did not win {conversion_failures} of them.",
                    interpretation="This may point to conversion technique or risk control after gaining an advantage.",
                    recommendation="When clearly ahead, prioritize king safety, trades that reduce counterplay, and stopping passed pawns.",
                )
            if _is_established(candidate):
                weakness_candidates.append(candidate)
            else:
                candidate.maturity = "emerging"
                candidate.kind = "emerging"
                emerging_candidates.append(candidate)
        elif games_with_peak >= 3 and conversion_rate is not None and conversion_rate >= 0.8:
            candidate = InsightCandidate(
                    kind="strength",
                    category="conversion",
                    key="conversion_strength",
                    title="Converting Advantages",
                    count=games_with_peak,
                    games_affected=games_with_peak,
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=200 * games_with_peak,
                    opportunity_count=games_with_peak,
                    pattern="You are converting clear advantages.",
                    evidence=f"You won {conversion.converted_games} of {games_with_peak} games where you reached clearly winning positions.",
                    interpretation="This is positive evidence that your advantage-conversion habits are holding up.",
                    recommendation="Keep reducing counterplay once ahead instead of looking for unnecessary complications.",
                )
            if _is_established(candidate):
                strength_candidates.append(candidate)
            else:
                candidate.maturity = "emerging"
                candidate.kind = "emerging"
                emerging_candidates.append(candidate)

    weaknesses = sorted((_to_insight(item) for item in weakness_candidates), key=lambda insight: insight.score, reverse=True)
    strengths = sorted((_to_insight(item) for item in strength_candidates), key=lambda insight: insight.score, reverse=True)
    emerging = sorted((_to_insight(item) for item in emerging_candidates), key=lambda insight: insight.score, reverse=True)
    return strengths[:5], weaknesses[:5], emerging[:5]
