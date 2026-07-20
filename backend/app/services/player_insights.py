from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from app.db.repository import StoredGame
from app.models.insight_schemas import PlayerInsight, PlayerInsightEvidence
from app.models.profile_schemas import GamePhase
from app.models.schemas import MistakeCategory, TacticalEvent

MIN_WEAKNESS_COUNT = 2
MIN_STRENGTH_COUNT = 2
RECENT_GAME_WINDOW = 8
OPENING_MAX_MOVE = 10
MIDDLEGAME_MAX_MOVE = 40

MOTIF_LABELS = {
    "checkmate": "mate threats",
    "fork": "fork awareness",
    "pin": "pin recognition",
    "skewer": "skewer awareness",
    "hanging_piece": "loose-piece awareness",
    "back_rank_tactic": "back-rank awareness",
    "promotion_tactic": "promotion tactics",
    "sacrifice": "sacrifice calculation",
    "removal_of_defender": "defender-removal awareness",
    "interference": "interference tactics",
    "overload": "overloaded-defender awareness",
    "discovered_attack": "discovered-attack awareness",
    "double_check": "double-check awareness",
    "trapped_piece": "trapped-piece awareness",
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


def _motif_label(motif: str) -> str:
    return MOTIF_LABELS.get(motif, motif.replace("_", " "))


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
    if total_games < 8:
        return "insufficient_data"
    if earlier == 0 and recent > 0:
        return "newly_emerging"
    if recent >= earlier + 2:
        return "worsening"
    if earlier >= recent + 2:
        return "improving"
    return "stable"


def _confidence(count: int, games_affected: int, total_games: int) -> float:
    if count <= 0 or total_games <= 0:
        return 0.0
    sample = min(1.0, count / 6)
    spread = min(1.0, games_affected / max(3, min(total_games, 8)))
    return round((0.6 * sample) + (0.4 * spread), 2)


def _score(candidate: InsightCandidate) -> float:
    recurrence = min(candidate.count / 6, 1.0)
    spread = min(candidate.games_affected / max(3, min(candidate.total_games, 8)), 1.0)
    severity = min(candidate.severity_cp / 600, 1.0)
    recent = 0.2 if candidate.recent_count > candidate.earlier_count else 0.0
    return round((0.35 * recurrence) + (0.25 * spread) + (0.25 * severity) + recent, 3)


def _sample_warning(candidate: InsightCandidate) -> str | None:
    if candidate.total_games < 5:
        return "Early signal from a small game sample."
    if candidate.games_affected < 2:
        return "Seen in one game so far; treat as tentative."
    return None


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
        confidence=_confidence(candidate.count, candidate.games_affected, candidate.total_games),
        score=_score(candidate),
        trend=trend,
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


def build_player_insights(games: list[StoredGame]) -> tuple[list[PlayerInsight], list[PlayerInsight]]:
    if not games:
        return [], []

    ordered_games = sorted(games, key=lambda game: game.created_at)
    total_games = len(ordered_games)
    recent_ids = {game.id for game in ordered_games[-RECENT_GAME_WINDOW:]}
    earlier_ids = {game.id for game in ordered_games[:-RECENT_GAME_WINDOW]}
    total_player_moves = sum(_player_move_count(game.pgn_text, game.player_color) for game in ordered_games) or 1
    issue_by_game_ply = {
        (game.id, issue.ply): issue
        for game in ordered_games
        for issue in game.issues
    }

    interaction_counts: Counter[tuple[str, str]] = Counter()
    interaction_games: dict[tuple[str, str], set[int]] = defaultdict(set)
    interaction_severity: Counter[tuple[str, str]] = Counter()
    interaction_phase_counts: Counter[tuple[str, str, GamePhase]] = Counter()
    recent_counts: Counter[tuple[str, str]] = Counter()
    earlier_counts: Counter[tuple[str, str]] = Counter()

    for game in ordered_games:
        for event in game.tactical_events:
            key = (event.motif, event.player_interaction)
            interaction_counts[key] += 1
            interaction_games[key].add(game.id)
            interaction_severity[key] += _event_severity(event)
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

    for motif in sorted({motif for motif, _interaction in interaction_counts}):
        missed = interaction_counts[(motif, "missed")]
        allowed = interaction_counts[(motif, "allowed")]
        found = interaction_counts[(motif, "found")]
        negative_count = missed + allowed
        negative_games = interaction_games[(motif, "missed")] | interaction_games[(motif, "allowed")]
        negative_severity = interaction_severity[(motif, "missed")] + interaction_severity[(motif, "allowed")]
        negative_key = (motif, "negative")
        recent_negative = recent_counts[(motif, "missed")] + recent_counts[(motif, "allowed")]
        earlier_negative = earlier_counts[(motif, "missed")] + earlier_counts[(motif, "allowed")]

        if negative_count >= MIN_WEAKNESS_COUNT and len(negative_games) >= 1:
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
            label = _motif_label(motif)
            category = "attacking" if missed > allowed else "defensive"
            weakness_candidates.append(
                InsightCandidate(
                    kind="weakness",
                    category=category,
                    key=f"{motif}_negative",
                    title=label.title(),
                    count=negative_count,
                    games_affected=len(negative_games),
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=negative_severity,
                    phase=phase,
                    recent_count=recent_negative,
                    earlier_count=earlier_negative,
                    pattern=f"{label.title()} is recurring as a {category} problem.",
                    evidence=(
                        f"You {' and '.join(interaction_text)} significant {label} event"
                        f"{'' if negative_count == 1 else 's'} across {len(negative_games)} of {total_games} games."
                    ),
                    interpretation=(
                        "The pattern is costing material or forcing chances."
                        if category == "attacking"
                        else "Opponents are getting this tactic after your moves, so the issue is defensive awareness."
                    ),
                    recommendation=WEAKNESS_RECOMMENDATIONS.get(
                        motif,
                        f"Add {_motif_label(motif)} to your pre-move tactical scan.",
                    ),
                )
            )

        found_games = interaction_games[(motif, "found")]
        if found >= MIN_STRENGTH_COUNT and found >= negative_count * 2 and len(found_games) >= 2:
            label = _motif_label(motif)
            strength_candidates.append(
                InsightCandidate(
                    kind="strength",
                    category="tactical",
                    key=f"{motif}_found",
                    title=label.title(),
                    count=found,
                    games_affected=len(found_games),
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=interaction_severity[(motif, "found")],
                    recent_count=recent_counts[(motif, "found")],
                    earlier_count=earlier_counts[(motif, "found")],
                    pattern=f"You are repeatedly finding {label}.",
                    evidence=(
                        f"You found {found} meaningful {label} tactic"
                        f"{'' if found == 1 else 's'} across {len(found_games)} games, with only {negative_count} missed or allowed."
                    ),
                    interpretation="This is positive tactical evidence, not just an absence of mistakes.",
                    recommendation=STRENGTH_RECOMMENDATIONS.get(
                        motif,
                        f"Keep using the calculation habit that helps you spot {_motif_label(motif)}.",
                    ),
                )
            )

    if severe_issue_count >= 3 and issue_phase_counts:
        phase, count = issue_phase_counts.most_common(1)[0]
        if count / severe_issue_count >= 0.45:
            weakness_candidates.append(
                InsightCandidate(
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
            )

    games_with_peak = 0
    conversion_failures = 0
    for game in ordered_games:
        had_winning = any(issue.eval_after_played_cp >= 200 for issue in game.issues)
        if not had_winning:
            continue
        games_with_peak += 1
        player_lost = (
            (game.player_color == "white" and game.summary.result == "0-1")
            or (game.player_color == "black" and game.summary.result == "1-0")
        )
        if player_lost:
            conversion_failures += 1
    if games_with_peak >= 2:
        if conversion_failures:
            weakness_candidates.append(
                InsightCandidate(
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
                    evidence=f"You reached clearly winning positions in {games_with_peak} games and lost {conversion_failures} of them.",
                    interpretation="The recurring cause is likely conversion technique or risk control after gaining an advantage.",
                    recommendation="When clearly ahead, prioritize king safety, trades that reduce counterplay, and stopping passed pawns.",
                )
            )
        elif games_with_peak >= 3:
            strength_candidates.append(
                InsightCandidate(
                    kind="strength",
                    category="conversion",
                    key="conversion_strength",
                    title="Converting Advantages",
                    count=games_with_peak,
                    games_affected=games_with_peak,
                    total_games=total_games,
                    total_player_moves=total_player_moves,
                    severity_cp=200 * games_with_peak,
                    pattern="You are converting clear advantages.",
                    evidence=f"You reached clearly winning positions in {games_with_peak} games without losing them.",
                    interpretation="This is positive evidence that your advantage-conversion habits are holding up.",
                    recommendation="Keep reducing counterplay once ahead instead of looking for unnecessary complications.",
                )
            )

    weaknesses = sorted((_to_insight(item) for item in weakness_candidates), key=lambda insight: insight.score, reverse=True)
    strengths = sorted((_to_insight(item) for item in strength_candidates), key=lambda insight: insight.score, reverse=True)
    return strengths[:5], weaknesses[:5]
