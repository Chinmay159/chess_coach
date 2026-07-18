from __future__ import annotations

from app.db.repository import StoredGame
from app.models.behavior_schemas import (
    BehaviorModel,
    ConversionIssues,
    DecisionProfile,
    RiskTakingStyle,
    TacticalMotifRates,
    StrategicPatterns,
    TacticalPatterns,
)
from app.models.profile_schemas import GamePhase
from app.services.behavior_scanner import aggregate_signals, scan_game

WINNING_CP = 200


def _rate(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 4)


def _motif_rates(agg) -> TacticalMotifRates:
    moves = max(agg.total_player_moves, 1)
    counts = agg.tactic_counts
    return TacticalMotifRates(
        fork=_rate(counts.get("fork", 0), moves),
        pin=_rate(counts.get("pin", 0), moves),
        skewer=_rate(counts.get("skewer", 0), moves),
        double_attack=_rate(counts.get("double_attack", 0), moves),
        discovered_attack=_rate(counts.get("discovered_attack", 0), moves),
        discovered_check=_rate(counts.get("discovered_check", 0), moves),
        double_check=_rate(counts.get("double_check", 0), moves),
        deflection=_rate(counts.get("deflection", 0), moves),
        decoy_attraction=_rate(counts.get("decoy_attraction", 0), moves),
        removal_of_defender=_rate(counts.get("removal_of_defender", 0), moves),
        overloading=_rate(counts.get("overloading", 0), moves),
        interference=_rate(counts.get("interference", 0), moves),
        clearance=_rate(counts.get("clearance", 0), moves),
        zwischenzug=_rate(counts.get("zwischenzug", 0), moves),
        trapped_piece=_rate(counts.get("trapped_piece", 0), moves),
        hanging_piece=_rate(counts.get("hanging_piece", 0), moves),
        back_rank_tactic=_rate(counts.get("back_rank_tactic", 0), moves),
        mating_net=_rate(counts.get("mating_net", 0), moves),
        promotion_tactic=_rate(counts.get("promotion_tactic", 0), moves),
        sacrifice=_rate(counts.get("sacrifice", 0), moves),
    )


def _games_with_winning_peak(games: list[StoredGame]) -> int:
    count = 0
    for game in games:
        if any(issue.eval_after_played_cp >= WINNING_CP for issue in game.issues):
            count += 1
    return count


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
                fork=0.0,
                pin=0.0,
                skewer=0.0,
                double_attack=0.0,
                discovered_attack=0.0,
                discovered_check=0.0,
                double_check=0.0,
                deflection=0.0,
                decoy_attraction=0.0,
                removal_of_defender=0.0,
                overloading=0.0,
                interference=0.0,
                clearance=0.0,
                zwischenzug=0.0,
                trapped_piece=0.0,
                hanging_piece=0.0,
                back_rank_tactic=0.0,
                mating_net=0.0,
                promotion_tactic=0.0,
                sacrifice=0.0,
            ),
            strategic_patterns=StrategicPatterns(
                development_delay_rate=0.0,
                king_safety_issues=0.0,
                center_control_issues=0.0,
            ),
            conversion_issues=ConversionIssues(won_positions_lost_rate=0.0),
            decision_profile=DecisionProfile(
                aggressiveness_score=50.0,
                risk_taking_style=RiskTakingStyle.BALANCED,
                common_loss_phase=GamePhase.MIDDLEGAME,
            ),
            top_behavioral_issues=[
                "No games stored yet — analyze PGNs with a user ID first.",
            ],
            top_strength_behaviors=[],
        )

    game_signals = [scan_game(game) for game in games]
    agg = aggregate_signals(game_signals)
    games_with_peak = _games_with_winning_peak(games)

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
        won_positions_lost_rate=_rate(
            agg.conversion_failures,
            max(games_with_peak, 1),
        ),
    )

    blunder_rate = _rate(agg.blunders, moves)
    aggressiveness = _aggressiveness_score(agg)
    decision = DecisionProfile(
        aggressiveness_score=aggressiveness,
        risk_taking_style=_risk_style(agg, blunder_rate, aggressiveness),
        common_loss_phase=_common_loss_phase(agg),
    )

    return BehaviorModel(
        total_games=total_games,
        tactical_patterns=tactical,
        tactical_motif_rates=_motif_rates(agg),
        strategic_patterns=strategic,
        conversion_issues=conversion,
        decision_profile=decision,
        top_behavioral_issues=_top_issues(tactical, strategic, conversion),
        top_strength_behaviors=_top_strengths(agg, tactical, strategic, conversion),
    )
