from __future__ import annotations

from dataclasses import dataclass

from app.db.repository import StoredGame
from app.models.behavior_schemas import (
    AdvancedTacticalMotifRates,
    BehaviorModel,
    ConversionIssues,
    CoreStyleDimensions,
    DecisionProfile,
    DecisionTendencies,
    GameStateBehavior,
    GameStateStyle,
    PlayStyleProfile,
    RiskTakingStyle,
    StyleDimension,
    StyleRateMetric,
    TacticalMotifRates,
    StrategicPatterns,
    TacticalPatterns,
)
from app.models.profile_schemas import GamePhase
from app.services.behavior_scanner import GameBehaviorSignals, aggregate_signals, scan_game
from app.services.player_insights import build_player_insights

WINNING_CP = 200
DRAWISH_CP = 80
DRAWN_LOSS_DRAWISH_CP = 80
DRAWN_LOSS_CLEARLY_LOSING_CP = -200
DRAWN_LOSS_CLEARLY_WINNING_CP = 200
DRAWN_LOSS_MIN_MOVE_NUMBER = 11
DRAWN_LOSS_MIN_EQUAL_SNAPSHOTS = 2
DRAWN_LOSS_MIN_WINDOW_PLIES = 4


@dataclass(frozen=True)
class EvalPoint:
    ply: int
    move_number: int
    eval_cp: int
    source: str


@dataclass(frozen=True)
class DrawnLossDetection:
    eligible: bool
    lost: bool
    evidence: dict | None = None


def _rate(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 4)


def _motif_rates(agg) -> TacticalMotifRates:
    games = max(agg.total_games, 1)
    counts = agg.tactic_game_counts
    return TacticalMotifRates(
        checkmate=_rate(counts.get("checkmate", 0), games),
        fork=_rate(counts.get("fork", 0), games),
        pin=_rate(counts.get("pin", 0), games),
        skewer=_rate(counts.get("skewer", 0), games),
        hanging_piece=_rate(counts.get("hanging_piece", 0), games),
        back_rank_tactic=_rate(counts.get("back_rank_tactic", 0), games),
        promotion_tactic=_rate(counts.get("promotion_tactic", 0), games),
        discovered_attack=_rate(counts.get("discovered_attack", 0), games),
    )


def _advanced_motif_rates(agg) -> AdvancedTacticalMotifRates:
    games = max(agg.total_games, 1)
    counts = agg.tactic_game_counts
    return AdvancedTacticalMotifRates(
        removal_of_defender=_rate(counts.get("removal_of_defender", 0), games),
        interference=_rate(counts.get("interference", 0), games),
        overload=_rate(counts.get("overload", 0), games),
        sacrifice=_rate(counts.get("sacrifice", 0), games),
        double_check=_rate(counts.get("double_check", 0), games),
        trapped_piece=_rate(counts.get("trapped_piece", 0), games),
    )


def _motif_interaction_rates(agg) -> dict[str, dict[str, float]]:
    moves = max(agg.total_player_moves, 1)
    rates: dict[str, dict[str, float]] = {}
    for (motif, interaction), count in agg.tactic_interaction_counts.items():
        motif_rates = rates.setdefault(
            motif,
            {"found": 0.0, "missed": 0.0, "allowed": 0.0},
        )
        motif_rates[interaction] = _rate(count, moves)
    return rates


def _is_player_loss(game: StoredGame) -> bool:
    result = game.summary.result
    if result == "1-0":
        return game.player_color == "black"
    if result == "0-1":
        return game.player_color == "white"
    return False


def _eval_timeline_points(game: StoredGame) -> list[EvalPoint]:
    raw_timeline = getattr(game, "eval_timeline", None)
    points: list[EvalPoint] = []
    if raw_timeline:
        for item in raw_timeline:
            ply = getattr(item, "ply", None)
            move_number = getattr(item, "move_number", None)
            eval_cp = getattr(item, "eval_cp", None)
            if isinstance(item, dict):
                ply = item.get("ply", ply)
                move_number = item.get("move_number", move_number)
                eval_cp = item.get("eval_cp", item.get("evaluation_cp", eval_cp))
            if ply is None or eval_cp is None:
                continue
            points.append(
                EvalPoint(
                    ply=int(ply),
                    move_number=int(move_number if move_number is not None else (int(ply) + 1) // 2),
                    eval_cp=int(eval_cp),
                    source="timeline",
                )
            )

    if points:
        return sorted(points, key=lambda point: point.ply)

    for issue in game.issues:
        points.append(
            EvalPoint(
                ply=issue.ply * 2 - 1,
                move_number=issue.move_number,
                eval_cp=issue.eval_before_cp,
                source="issue_before",
            )
        )
        points.append(
            EvalPoint(
                ply=issue.ply * 2,
                move_number=issue.move_number,
                eval_cp=issue.eval_after_played_cp,
                source="issue_after",
            )
        )
    return sorted(points, key=lambda point: point.ply)


def _drawn_position_loss_detection(game: StoredGame) -> DrawnLossDetection:
    points = [
        point
        for point in _eval_timeline_points(game)
        if point.move_number >= DRAWN_LOSS_MIN_MOVE_NUMBER
    ]
    if not points:
        return DrawnLossDetection(eligible=False, lost=False)

    equal_window: list[EvalPoint] = []
    best_window: list[EvalPoint] = []
    was_clearly_winning = False

    for point in points:
        if point.eval_cp >= DRAWN_LOSS_CLEARLY_WINNING_CP:
            was_clearly_winning = True
            equal_window = []
            continue
        if abs(point.eval_cp) <= DRAWN_LOSS_DRAWISH_CP:
            equal_window.append(point)
            if (
                len(equal_window) >= DRAWN_LOSS_MIN_EQUAL_SNAPSHOTS
                and equal_window[-1].ply - equal_window[0].ply >= DRAWN_LOSS_MIN_WINDOW_PLIES
            ):
                best_window = list(equal_window)
            continue
        if point.eval_cp <= DRAWN_LOSS_CLEARLY_LOSING_CP:
            break
        equal_window = []

    if was_clearly_winning:
        return DrawnLossDetection(eligible=False, lost=False)
    if not best_window:
        return DrawnLossDetection(eligible=False, lost=False)

    if not _is_player_loss(game):
        return DrawnLossDetection(eligible=True, lost=False)

    for issue in game.issues:
        if issue.move_number < DRAWN_LOSS_MIN_MOVE_NUMBER:
            continue
        category = issue.category.value if hasattr(issue.category, "value") else str(issue.category)
        if category not in {"mistake", "blunder"}:
            continue
        if abs(issue.eval_before_cp) > DRAWN_LOSS_DRAWISH_CP:
            continue
        if issue.eval_after_played_cp > DRAWN_LOSS_CLEARLY_LOSING_CP:
            continue
        if issue.ply < best_window[-1].ply // 2:
            continue
        return DrawnLossDetection(
            eligible=True,
            lost=True,
            evidence={
                "game_id": game.id,
                "public_id": game.public_id,
                "window_start_ply": best_window[0].ply,
                "window_end_ply": best_window[-1].ply,
                "window_start_move": best_window[0].move_number,
                "window_end_move": best_window[-1].move_number,
                "collapse_ply": issue.ply,
                "collapse_move_number": issue.move_number,
                "collapse_move": issue.player_move,
                "eval_before_cp": issue.eval_before_cp,
                "eval_after_cp": issue.eval_after_played_cp,
                "source": best_window[-1].source,
            },
        )

    return DrawnLossDetection(eligible=True, lost=False)


def _conversion_position_counts(games: list[StoredGame]) -> tuple[int, int, int, int, list[dict]]:
    winning_eligible = 0
    winning_lost = 0
    drawn_eligible = 0
    drawn_lost = 0
    drawn_loss_evidence: list[dict] = []

    for game in games:
        had_winning_snapshot = any(
            issue.eval_before_cp >= WINNING_CP or issue.eval_after_played_cp >= WINNING_CP
            for issue in game.issues
        )
        drawn_detection = _drawn_position_loss_detection(game)
        player_lost = _is_player_loss(game)

        if had_winning_snapshot:
            winning_eligible += 1
            if player_lost:
                winning_lost += 1
        if not had_winning_snapshot and drawn_detection.eligible:
            drawn_eligible += 1
            if drawn_detection.lost:
                drawn_lost += 1
                if drawn_detection.evidence is not None:
                    drawn_loss_evidence.append(drawn_detection.evidence)

    return winning_eligible, winning_lost, drawn_eligible, drawn_lost, drawn_loss_evidence


def _aggressiveness_score(agg) -> float:
    if agg.total_player_moves <= 0:
        return 50.0
    forcing_rate = agg.capture_or_check_moves / agg.total_player_moves
    return round(min(100.0, max(0.0, forcing_rate * 140)), 1)


def _risk_style(agg, blunder_rate: float, aggressiveness: float) -> RiskTakingStyle:
    if blunder_rate >= 0.04 and aggressiveness >= 55:
        return RiskTakingStyle.AGGRESSIVE
    if blunder_rate <= 0.02 and aggressiveness <= 45:
        return RiskTakingStyle.CONSERVATIVE
    return RiskTakingStyle.BALANCED


def _common_loss_phase(agg) -> GamePhase:
    if not agg.phase_loss_counts:
        return GamePhase.MIDDLEGAME
    return agg.phase_loss_counts.most_common(1)[0][0]


def _confidence(opportunities: int, games: int) -> float:
    if opportunities <= 0 or games <= 0:
        return 0.0
    opportunity_confidence = min(1.0, opportunities / 20)
    game_confidence = min(1.0, games / 6)
    return round((0.65 * opportunity_confidence) + (0.35 * game_confidence), 2)


def _style_rate_metric(agg, key: str) -> StyleRateMetric:
    opportunities = agg.style_counts[(key, "opportunities")]
    choices = agg.style_counts[(key, "choices")]
    games = agg.style_game_counts[(key, "opportunities")]
    return StyleRateMetric(
        rate=_rate(choices, opportunities),
        opportunities=opportunities,
        choices_matching_tendency=choices,
        games_with_evidence=games,
        confidence=_confidence(opportunities, games),
    )


def _style_dimension(agg, key: str) -> StyleDimension:
    metric = _style_rate_metric(agg, key)
    return StyleDimension(
        score=round(metric.rate * 100, 1),
        confidence=metric.confidence,
        evidence_count=metric.opportunities,
        games_with_evidence=metric.games_with_evidence,
        trend=metric.trend,
    )


def _state_rate(agg, key: str, state: str) -> float:
    return _rate(
        agg.style_counts[(key, state, "choices")],
        agg.style_counts[(key, state, "opportunities")],
    )


def _state_games(agg, key: str, state: str) -> int:
    return agg.style_game_counts[(key, state, "opportunities")]


def _state_opportunities(agg, state: str) -> int:
    keys = ("initiative", "forcing", "risk", "simplification", "tactical", "counterplay")
    return max(agg.style_counts[(key, state, "opportunities")] for key in keys)


def _state_confidence(agg, state: str) -> float:
    opportunities = _state_opportunities(agg, state)
    games = max(
        agg.style_game_counts[(key, state, "opportunities")]
        for key in ("initiative", "forcing", "risk", "simplification", "tactical", "counterplay")
    )
    return _confidence(opportunities, games)


def _game_state_style(agg, state: str) -> GameStateStyle:
    return GameStateStyle(
        simplification_rate=_state_rate(agg, "simplification", state),
        simplification_choices=agg.style_counts[("simplification", state, "choices")],
        simplification_opportunities=agg.style_counts[("simplification", state, "opportunities")],
        simplification_games_with_evidence=_state_games(agg, "simplification", state),
        forcing_move_rate=_state_rate(agg, "forcing", state),
        forcing_move_choices=agg.style_counts[("forcing", state, "choices")],
        forcing_move_opportunities=agg.style_counts[("forcing", state, "opportunities")],
        forcing_move_games_with_evidence=_state_games(agg, "forcing", state),
        risk_rate=_state_rate(agg, "risk", state),
        risk_choices=agg.style_counts[("risk", state, "choices")],
        risk_opportunities=agg.style_counts[("risk", state, "opportunities")],
        risk_games_with_evidence=_state_games(agg, "risk", state),
        initiative_rate=_state_rate(agg, "initiative", state),
        initiative_choices=agg.style_counts[("initiative", state, "choices")],
        initiative_opportunities=agg.style_counts[("initiative", state, "opportunities")],
        initiative_games_with_evidence=_state_games(agg, "initiative", state),
        tactical_rate=_state_rate(agg, "tactical", state),
        tactical_choices=agg.style_counts[("tactical", state, "choices")],
        tactical_opportunities=agg.style_counts[("tactical", state, "opportunities")],
        tactical_games_with_evidence=_state_games(agg, "tactical", state),
        counterplay_rate=_state_rate(agg, "counterplay", state),
        counterplay_choices=agg.style_counts[("counterplay", state, "choices")],
        counterplay_opportunities=agg.style_counts[("counterplay", state, "opportunities")],
        counterplay_games_with_evidence=_state_games(agg, "counterplay", state),
        sacrifice_rate=_state_rate(agg, "sacrifice", state),
        sacrifice_choices=agg.style_counts[("sacrifice", state, "choices")],
        sacrifice_opportunities=agg.style_counts[("sacrifice", state, "opportunities")],
        sacrifice_games_with_evidence=_state_games(agg, "sacrifice", state),
        queen_trade_rate=_state_rate(agg, "queen_trade", state),
        queen_trade_choices=agg.style_counts[("queen_trade", state, "choices")],
        queen_trade_opportunities=agg.style_counts[("queen_trade", state, "opportunities")],
        queen_trade_games_with_evidence=_state_games(agg, "queen_trade", state),
        confidence=_state_confidence(agg, state),
    )


def _style_summary(profile: PlayStyleProfile) -> str:
    core = profile.core_dimensions
    tendencies = profile.decision_tendencies
    parts: list[str] = []

    if core.initiative_seeking.confidence >= 0.45:
        if core.initiative_seeking.score >= 60:
            parts.append("You tend to seek initiative and forcing replies")
        elif core.initiative_seeking.score <= 35:
            parts.append("You tend to choose quieter, less forcing continuations")

    if core.risk_taking.confidence >= 0.45:
        if core.risk_taking.score >= 25:
            parts.append("you are comfortable accepting material or king-safety risk")
        elif core.risk_taking.score <= 8:
            parts.append("you are conservative with material and king safety")

    if tendencies.simplification.confidence >= 0.45:
        if tendencies.simplification.rate >= 0.6:
            parts.append("you often simplify when exchanges are available")
        elif tendencies.simplification.rate <= 0.3:
            parts.append("you often keep complexity on the board")

    behind = profile.game_state_behavior.behind
    if behind.confidence >= 0.45 and behind.counterplay_rate >= 0.55:
        parts.append("when behind, you usually look for active counterplay")

    if not parts:
        return "Not enough repeated style evidence yet."

    sentence = "; ".join(parts)
    return f"{sentence[0].upper()}{sentence[1:]}."


def _play_style_profile(agg) -> PlayStyleProfile:
    profile = PlayStyleProfile(
        core_dimensions=CoreStyleDimensions(
            aggressiveness=_style_dimension(agg, "aggression"),
            initiative_seeking=_style_dimension(agg, "initiative"),
            risk_taking=_style_dimension(agg, "risk"),
            tactical_preference=_style_dimension(agg, "tactical"),
        ),
        decision_tendencies=DecisionTendencies(
            simplification=_style_rate_metric(agg, "simplification"),
            queen_trades=_style_rate_metric(agg, "queen_trade"),
            forcing_moves=_style_rate_metric(agg, "forcing"),
            sacrifice_tendency=_style_rate_metric(agg, "sacrifice"),
            counterplay=_style_rate_metric(agg, "counterplay"),
        ),
        game_state_behavior=GameStateBehavior(
            ahead=_game_state_style(agg, "ahead"),
            equal=_game_state_style(agg, "equal"),
            behind=_game_state_style(agg, "behind"),
        ),
    )
    profile.style_summary = _style_summary(profile)
    return profile


def _top_issues(
    tactical: TacticalPatterns,
    strategic: StrategicPatterns,
    conversion: ConversionIssues,
) -> list[str]:
    ranked: list[tuple[float, str]] = []

    if tactical.hanging_piece_frequency >= 0.02:
        ranked.append(
            (
                tactical.hanging_piece_frequency,
                "Leaves pieces undefended before large evaluation drops.",
            )
        )
    if tactical.missed_tactical_opportunities >= 0.03:
        ranked.append(
            (
                tactical.missed_tactical_opportunities,
                "Misses forcing tactical chances (captures/checks) flagged by the engine.",
            )
        )
    if tactical.missed_mate_opportunities >= 0.01:
        ranked.append(
            (
                tactical.missed_mate_opportunities,
                "Misses forced mate opportunities that can swing the game.",
            )
        )
    if tactical.fork_related_blunders >= 0.01:
        ranked.append(
            (
                tactical.fork_related_blunders,
                "Blunders tied to capture-based tactics (fork/double-attack patterns).",
            )
        )
    if strategic.development_delay_rate >= 0.25:
        ranked.append(
            (
                strategic.development_delay_rate,
                "Slow piece development in the opening correlates with your errors.",
            )
        )
    if strategic.king_safety_issues >= 0.2:
        ranked.append(
            (
                strategic.king_safety_issues,
                "King safety is often neglected (delayed castling / exposed king).",
            )
        )
    if strategic.center_control_issues >= 0.2:
        ranked.append(
            (
                strategic.center_control_issues,
                "Weak central presence early often precedes your mistakes.",
            )
        )
    if conversion.won_positions_lost_rate >= 0.2:
        ranked.append(
            (
                conversion.won_positions_lost_rate,
                "Struggles to convert winning positions into results.",
            )
        )

    ranked.sort(key=lambda item: item[0], reverse=True)
    result = [text for _, text in ranked[:5]]
    if not result:
        result.append("No dominant behavioral pattern yet — analyze more games.")
    return result


def _top_strengths(
    agg,
    tactical: TacticalPatterns,
    strategic: StrategicPatterns,
    conversion: ConversionIssues,
) -> list[str]:
    strengths: list[str] = []

    if tactical.hanging_piece_frequency < 0.01:
        strengths.append("Rarely hangs pieces before eval collapses.")
    if tactical.missed_tactical_opportunities < 0.02:
        strengths.append("Finds forcing tactics more reliably than typical club patterns.")
    if strategic.development_delay_rate < 0.15:
        strengths.append("Usually develops pieces on time in the opening.")
    if strategic.king_safety_issues < 0.1:
        strengths.append("King safety is generally handled well.")
    if conversion.won_positions_lost_rate < 0.1:
        strengths.append("Converts winning positions at a solid rate.")
    if agg.blunders == 0 and agg.total_player_moves > 20:
        strengths.append("Very few blunders across your stored archive.")

    if not strengths:
        strengths.append("Keep building your archive to surface clear strength patterns.")
    return strengths[:5]


def build_behavior_model(games: list[StoredGame]) -> BehaviorModel:
    game_signals = [scan_game(game) for game in games]
    return build_behavior_model_from_signals(games, game_signals)


def build_behavior_model_from_signals(
    games: list[StoredGame],
    game_signals: list[GameBehaviorSignals],
) -> BehaviorModel:
    if not games:
        return BehaviorModel(
            total_games=0,
            tactical_patterns=TacticalPatterns(
                hanging_piece_frequency=0.0,
                missed_tactical_opportunities=0.0,
                missed_mate_opportunities=0.0,
                fork_related_blunders=0.0,
            ),
            tactical_motif_rates=TacticalMotifRates(
                checkmate=0.0,
                fork=0.0,
                pin=0.0,
                skewer=0.0,
                hanging_piece=0.0,
                back_rank_tactic=0.0,
                promotion_tactic=0.0,
                discovered_attack=0.0,
            ),
            advanced_tactical_motif_rates=AdvancedTacticalMotifRates(
                removal_of_defender=0.0,
                interference=0.0,
                overload=0.0,
                sacrifice=0.0,
                double_check=0.0,
                trapped_piece=0.0,
            ),
            tactical_motif_interaction_rates={},
            strategic_patterns=StrategicPatterns(
                development_delay_rate=0.0,
                king_safety_issues=0.0,
                center_control_issues=0.0,
            ),
            conversion_issues=ConversionIssues(
                won_positions_lost_rate=0.0,
                drawn_positions_lost_rate=0.0,
            ),
            decision_profile=DecisionProfile(
                aggressiveness_score=50.0,
                forcing_move_rate=0.0,
                risk_taking_style=RiskTakingStyle.BALANCED,
                common_loss_phase=GamePhase.MIDDLEGAME,
            ),
            play_style=PlayStyleProfile(),
            top_behavioral_issues=[
                "No games stored yet — analyze PGNs with a user ID first.",
            ],
            top_strength_behaviors=[],
            weakness_insights=[],
            strength_insights=[],
            emerging_insights=[],
        )

    agg = aggregate_signals(game_signals)
    winning_eligible, winning_lost, drawn_eligible, drawn_lost, drawn_loss_evidence = _conversion_position_counts(games)

    moves = max(agg.total_player_moves, 1)
    total_games = max(agg.total_games, 1)

    tactical = TacticalPatterns(
        hanging_piece_frequency=_rate(agg.hanging_piece_events, moves),
        missed_tactical_opportunities=_rate(agg.tactical_misses, moves),
        missed_mate_opportunities=_rate(agg.missed_mates, moves),
        fork_related_blunders=_rate(agg.fork_related_blunders, moves),
    )
    strategic = StrategicPatterns(
        development_delay_rate=_rate(agg.development_delay_games, total_games),
        king_safety_issues=_rate(agg.king_safety_events, total_games),
        center_control_issues=_rate(agg.center_control_events, total_games),
    )
    conversion = ConversionIssues(
        won_positions_lost_rate=_rate(winning_lost or agg.conversion_failures, winning_eligible),
        drawn_positions_lost_rate=_rate(drawn_lost, drawn_eligible),
        drawn_positions_lost_evidence=drawn_loss_evidence,
        drawn_positions_lost_eligible_games=drawn_eligible,
    )

    blunder_rate = _rate(agg.blunders, moves)
    aggressiveness = _aggressiveness_score(agg)
    decision = DecisionProfile(
        aggressiveness_score=aggressiveness,
        forcing_move_rate=_rate(agg.capture_or_check_moves, moves),
        risk_taking_style=_risk_style(agg, blunder_rate, aggressiveness),
        common_loss_phase=_common_loss_phase(agg),
    )
    play_style = _play_style_profile(agg)

    strength_insights, weakness_insights, emerging_insights = build_player_insights(games)

    return BehaviorModel(
        total_games=total_games,
        tactical_patterns=tactical,
        tactical_motif_rates=_motif_rates(agg),
        advanced_tactical_motif_rates=_advanced_motif_rates(agg),
        tactical_motif_interaction_rates=_motif_interaction_rates(agg),
        strategic_patterns=strategic,
        conversion_issues=conversion,
        decision_profile=decision,
        play_style=play_style,
        top_behavioral_issues=[
            f"{insight.pattern} {insight.evidence} {insight.recommendation}"
            for insight in weakness_insights
        ]
        or _top_issues(tactical, strategic, conversion),
        top_strength_behaviors=[
            f"{insight.pattern} {insight.evidence} {insight.recommendation}"
            for insight in strength_insights
        ]
        or _top_strengths(agg, tactical, strategic, conversion),
        weakness_insights=weakness_insights,
        strength_insights=strength_insights,
        emerging_insights=emerging_insights,
    )
