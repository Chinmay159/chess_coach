from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from app.db.repository import StoredGame
from app.models.behavior_schemas import BehaviorModel, GameStateStyle, StyleDimension, StyleRateMetric
from app.models.coach_schemas import CoachMessage
from app.models.insight_schemas import PlayerInsight
from app.models.profile_schemas import PlayerProfile

TOPIC_KEYWORDS = {
    "overall_improvement": {"work on", "focus", "improve", "biggest", "priority", "priorities", "next"},
    "strengths": {"strength", "good at", "best at", "strong"},
    "weaknesses": {"weakness", "struggle", "worst", "weak", "mistake", "blunder"},
    "tactical_ability": {"tactic", "tactical", "motif", "fork", "pin", "skewer", "mate", "sacrifice", "overload"},
    "play_style": {"style", "player", "kind of player", "positional", "tactical"},
    "aggressiveness_risk": {"aggressive", "risk", "initiative", "forcing", "attack", "sacrifice"},
    "conversion": {"winning", "convert", "conversion", "won position", "drawn", "preserve"},
    "game_phase": {"opening", "middlegame", "endgame", "phase"},
    "progress_trends": {"improving", "improve", "progress", "trend", "worse", "better"},
    "training_recommendations": {"train", "training", "study", "practice", "drill", "week", "next game"},
}

MOTIF_ALIASES = {
    "mate": "checkmate",
    "checkmate": "checkmate",
    "fork": "fork",
    "pin": "pin",
    "skewer": "skewer",
    "loose": "hanging_piece",
    "hanging": "hanging_piece",
    "back rank": "back_rank_tactic",
    "promotion": "promotion_tactic",
    "sacrifice": "sacrifice",
    "defender": "removal_of_defender",
    "interference": "interference",
    "overload": "overload",
    "discovered": "discovered_attack",
    "double check": "double_check",
    "trapped": "trapped_piece",
}

POSITION_ANALYSIS_MARKERS = {
    "fen",
    "best move",
    "analyze this position",
    "analyze the position",
    "analyze this game",
    "engine line",
    "what should i play",
}

NON_CHESS_KEYWORDS = {
    "weather",
    "forecast",
    "stock price",
    "recipe",
    "movie",
    "football",
    "basketball",
    "baseball",
    "politics",
}

GENERAL_CHESS_KEYWORDS = {
    "what is",
    "explain",
    "lucena",
    "philidor",
    "opposition",
    "endgame",
    "tactic",
    "strategy",
    "pawn structure",
}

OPENING_KEYWORDS = {
    "opening",
    "ruy lopez",
    "sicilian",
    "french defense",
    "caro-kann",
    "queen's gambit",
    "london system",
    "king's indian",
    "najdorf",
}

PLAYER_SPECIFIC_KEYWORDS = {
    "my ",
    "me ",
    "i ",
    "work on",
    "weakness",
    "strength",
    "play style",
    "am i",
    "do i",
    "improving",
    "train",
    "next game",
}


@dataclass(frozen=True)
class CoachContext:
    category: str
    topics: list[str]
    context_text: str


class CoachContextBuilder:
    def build(
        self,
        *,
        question: str,
        history: list[CoachMessage],
        games: list[StoredGame],
        profile: PlayerProfile,
        behavior: BehaviorModel,
    ) -> CoachContext:
        category = self.classify_question(question)
        topics = self._topics(question, history) if category != "non_chess" else []
        motifs = self._requested_motifs(question, history)
        recently_used = self._recent_context_notes(history)
        lines = [
            f"QUESTION CATEGORY: {category}",
            *self._category_guidance(category),
        ]

        include_player_context = category in {
            "player_specific_coaching",
            "opening_general_strategic_discussion",
            "position_specific_chess_discussion",
        }
        if include_player_context:
            lines.extend(
                [
                    "PLAYER CONTEXT",
                    f"Total analyzed games: {profile.total_games}",
                    f"Win rate: {profile.win_rate}",
                    f"Average centipawn loss: {profile.avg_centipawn_loss}",
                    f"Blunder/mistake/inaccuracy rates: {profile.blunder_rate}/{profile.mistake_rate}/{profile.inaccuracy_rate}",
                    f"Most common phase of loss: {profile.most_common_phase_of_loss.value}",
                ]
            )
        else:
            lines.append("PLAYER CONTEXT: intentionally omitted unless directly relevant to this question.")

        if recently_used:
            lines.extend(
                [
                    "Recently used context to avoid unnecessary repetition:",
                    *[f"- {note}" for note in recently_used],
                ]
            )

        if include_player_context and self._needs(topics, "weaknesses", "overall_improvement", "training_recommendations", "game_phase", "progress_trends"):
            lines.extend(self._insight_lines("Established weaknesses", profile.weakness_insights[:6]))

        if include_player_context and self._needs(topics, "strengths", "overall_improvement", "play_style"):
            lines.extend(self._insight_lines("Established strengths", profile.strength_insights[:5]))

        if include_player_context and category == "player_specific_coaching" and self._needs(topics, "weaknesses", "strengths", "overall_improvement", "progress_trends", "game_phase"):
            lines.extend(self._insight_lines("Emerging patterns", profile.emerging_insights[:5]))

        if include_player_context and category == "player_specific_coaching" and self._needs(topics, "overall_improvement", "training_recommendations"):
            lines.extend(self._priority_lines(profile.weakness_insights, profile.emerging_insights))

        if include_player_context and (self._needs(topics, "tactical_ability", "weaknesses", "strengths", "overall_improvement") or motifs):
            lines.extend(self._tactical_lines(games, motifs))

        if include_player_context and self._needs(topics, "play_style", "aggressiveness_risk", "conversion", "overall_improvement"):
            lines.extend(self._play_style_lines(behavior))

        if include_player_context and self._needs(topics, "conversion", "game_phase", "overall_improvement"):
            lines.extend(self._strategic_lines(behavior))

        if include_player_context and self._needs(topics, "progress_trends"):
            lines.extend(self._trend_lines(profile))

        if any(marker in question.lower() for marker in POSITION_ANALYSIS_MARKERS):
            lines.append("Limitation: The user may be asking for independent position/game analysis. The coach must decline that and explain it uses already analyzed SecondMove data, not engine calculation.")

        lines.append("Evidence rule: state facts as facts, cross-signal connections as cautious inferences, and do not invent unsupported causes.")
        lines.append("Language rule: do not use perfect, mastered, always, or never for finite samples. Prefer sample-aware wording.")
        lines.append("Visibility rule: do not expose raw backend scores or confidence decimals unless the user explicitly asks how confident the system is.")
        return CoachContext(category=category, topics=topics, context_text="\n".join(lines))

    def classify_question(self, question: str) -> str:
        text = question.lower()
        if any(keyword in text for keyword in NON_CHESS_KEYWORDS):
            return "non_chess"
        if any(marker in text for marker in POSITION_ANALYSIS_MARKERS) or (
            any(move_hint in text for move_hint in {"played", "opponent", "position", "move"})
            and any(chess_hint in text for chess_hint in {"na5", "c5", "what should", "best"})
        ):
            return "position_specific_chess_discussion"
        if any(keyword in text for keyword in OPENING_KEYWORDS):
            return "opening_general_strategic_discussion"
        if any(keyword in text for keyword in PLAYER_SPECIFIC_KEYWORDS):
            return "player_specific_coaching"
        if any(keyword in text for keyword in GENERAL_CHESS_KEYWORDS):
            return "general_chess_knowledge"
        return "general_chess_knowledge"

    def _category_guidance(self, category: str) -> list[str]:
        guidance = {
            "player_specific_coaching": [
                "Use relevant SecondMove data. Do not automatically mention the top weakness unless it answers the current question.",
            ],
            "general_chess_knowledge": [
                "Answer from general chess knowledge. Do not inject Player Model weaknesses or priorities.",
            ],
            "opening_general_strategic_discussion": [
                "Give useful general opening/strategy guidance. Use player context only when it materially helps.",
            ],
            "position_specific_chess_discussion": [
                "Discuss common plans, motifs, and typical ideas cautiously.",
                "Do not claim a move is objectively best without deterministic SecondMove analysis.",
                "Use phrasing like: In many positions like this, A common plan is, or Without the exact position I cannot say this is best.",
            ],
            "non_chess": [
                "Briefly say SecondMove Coach focuses on chess. Do not add unrelated Player Model advice.",
            ],
        }
        return guidance[category]

    def _recent_context_notes(self, history: list[CoachMessage]) -> list[str]:
        text = " ".join(message.content for message in history[-6:]).lower()
        notes = []
        for label, keywords in {
            "middlegame errors were already discussed recently": {"middlegame"},
            "candidate-move checklist was already discussed recently": {"candidate move", "candidate-move"},
            "fork comparison was already discussed recently": {"fork"},
            "tactical strengths were already discussed recently": {"tactical strength", "strengths"},
        }.items():
            if any(keyword in text for keyword in keywords):
                notes.append(label)
        return notes[:4]

    def _topics(self, question: str, history: list[CoachMessage]) -> list[str]:
        text = " ".join([message.content for message in history[-4:]] + [question]).lower()
        topics = [
            topic
            for topic, keywords in TOPIC_KEYWORDS.items()
            if any(keyword in text for keyword in keywords)
        ]
        return topics or ["general_player_question"]

    def _requested_motifs(self, question: str, history: list[CoachMessage]) -> list[str]:
        text = " ".join([message.content for message in history[-4:]] + [question]).lower()
        motifs = {motif for word, motif in MOTIF_ALIASES.items() if word in text}
        return sorted(motifs)

    def _needs(self, topics: list[str], *wanted: str) -> bool:
        return any(topic in topics for topic in wanted)

    def _insight_lines(self, label: str, insights: list[PlayerInsight]) -> list[str]:
        if not insights:
            return [f"{label}: none available."]
        lines = [f"{label}:"]
        for insight in insights:
            evidence = insight.evidence_details
            lines.append(
                "- "
                f"{insight.title}: {insight.pattern} Evidence: {insight.evidence} "
                f"Interpretation: {insight.interpretation} Recommendation: {insight.recommendation} "
                f"evidence_strength={self._evidence_strength(insight.confidence, evidence.count, evidence.games_affected)}, trend={insight.trend}, maturity={insight.maturity}, "
                f"count={evidence.count}, games={evidence.games_affected}/{evidence.total_games}, "
                f"severity_cp={evidence.severity_cp}, phase={evidence.phase}, sample_warning={evidence.sample_warning}"
            )
        return lines

    def _priority_lines(self, weaknesses: list[PlayerInsight], emerging: list[PlayerInsight]) -> list[str]:
        candidates = list(weaknesses) + list(emerging)
        ranked = sorted(
            candidates,
            key=lambda item: (
                0 if item.maturity == "established" else -1,
                item.score,
                item.confidence,
                item.evidence_details.severity_cp,
            ),
            reverse=True,
        )[:4]
        if not ranked:
            return ["Current priorities: none available from structured profile yet."]
        lines = ["Current priorities derived deterministically from Player Model:"]
        for index, insight in enumerate(ranked, start=1):
            lines.append(
                f"- rank {index}: {insight.title}; evidence_strength={self._evidence_strength(insight.confidence, insight.evidence_details.count, insight.evidence_details.games_affected)}; "
                f"trend={insight.trend}; maturity={insight.maturity}; focus={insight.recommendation}; evidence={insight.evidence}"
            )
        return lines

    def _tactical_lines(self, games: list[StoredGame], motifs: list[str]) -> list[str]:
        counts: dict[str, Counter[str]] = defaultdict(Counter)
        game_ids: dict[str, set[int]] = defaultdict(set)
        severity_totals: Counter[str] = Counter()
        for game in games:
            for event in game.tactical_events:
                if motifs and event.motif not in motifs:
                    continue
                interaction = event.player_interaction
                if interaction not in {"found", "missed", "allowed"}:
                    continue
                counts[event.motif][interaction] += 1
                game_ids[event.motif].add(game.id)
                severity_totals[event.motif] += self._event_severity(event)

        if not counts:
            return ["Relevant tactical tendencies: no matching tactical event data available."]
        lines = [
            "Relevant tactical tendencies from structured tactical_events:",
            "Ranking guidance: compare found, missed, allowed, opportunities, games represented, severity, and sample size. Do not rank motifs by raw found counts alone.",
        ]
        for motif, counter in sorted(counts.items(), key=lambda item: self._motif_balance_score(item[1], len(game_ids[item[0]]), severity_totals[item[0]]), reverse=True)[:8]:
            opportunities = counter["found"] + counter["missed"] + counter["allowed"]
            data_quality = self._tactical_data_quality(opportunities, len(game_ids[motif]))
            avg_severity = round(severity_totals[motif] / max(opportunities, 1))
            lines.append(
                f"- {motif}: found={counter['found']}, missed={counter['missed']}, allowed={counter['allowed']}, "
                f"meaningful_opportunities={opportunities}, games_represented={len(game_ids[motif])}, "
                f"avg_event_severity_cp={avg_severity}, data_quality={data_quality}. "
                f"Interpretation note: no detected misses is positive but not proof of perfection."
            )
        return lines

    def _play_style_lines(self, behavior: BehaviorModel) -> list[str]:
        play = behavior.play_style
        lines = [
            "Relevant play style:",
            f"- Summary: {play.style_summary}",
            self._dimension_line("aggressiveness", play.core_dimensions.aggressiveness),
            self._dimension_line("initiative_seeking", play.core_dimensions.initiative_seeking),
            self._dimension_line("risk_taking", play.core_dimensions.risk_taking),
            self._dimension_line("tactical_preference", play.core_dimensions.tactical_preference),
            self._rate_line("simplification", play.decision_tendencies.simplification),
            self._rate_line("queen_trades", play.decision_tendencies.queen_trades),
            self._rate_line("forcing_moves", play.decision_tendencies.forcing_moves),
            self._rate_line("sacrifice_tendency", play.decision_tendencies.sacrifice_tendency),
            self._rate_line("counterplay", play.decision_tendencies.counterplay),
            self._state_line("when_winning", play.game_state_behavior.ahead),
            self._state_line("when_equal", play.game_state_behavior.equal),
            self._state_line("when_losing", play.game_state_behavior.behind),
            f"- Decision profile: aggressiveness_score={behavior.decision_profile.aggressiveness_score} (meaning: style indicator, not a value judgment), forcing_move_rate={behavior.decision_profile.forcing_move_rate}, risk_taking_style={behavior.decision_profile.risk_taking_style.value}",
        ]
        return lines

    def _dimension_line(self, label: str, dimension: StyleDimension) -> str:
        return f"- {label}: score={dimension.score}, evidence_strength={self._evidence_strength(dimension.confidence, dimension.evidence_count, dimension.games_with_evidence)}, evidence={dimension.evidence_count}, games={dimension.games_with_evidence}, trend={dimension.trend}"

    def _rate_line(self, label: str, metric: StyleRateMetric) -> str:
        return f"- {label}: rate={metric.rate}, choices={metric.choices_matching_tendency}/{metric.opportunities}, games={metric.games_with_evidence}, evidence_strength={self._evidence_strength(metric.confidence, metric.choices_matching_tendency, metric.games_with_evidence)}, trend={metric.trend}"

    def _state_line(self, label: str, state: GameStateStyle) -> str:
        return (
            f"- {label}: simplification={state.simplification_choices}/{state.simplification_opportunities}, "
            f"forcing={state.forcing_move_choices}/{state.forcing_move_opportunities}, risk={state.risk_choices}/{state.risk_opportunities}, "
            f"initiative={state.initiative_choices}/{state.initiative_opportunities}, tactical={state.tactical_choices}/{state.tactical_opportunities}, "
            f"counterplay={state.counterplay_choices}/{state.counterplay_opportunities}, sacrifices={state.sacrifice_choices}/{state.sacrifice_opportunities}, "
            f"queen_trades={state.queen_trade_choices}/{state.queen_trade_opportunities}, evidence_strength={self._evidence_strength(state.confidence, state.forcing_move_choices + state.risk_choices + state.initiative_choices, 0)}"
        )

    def _strategic_lines(self, behavior: BehaviorModel) -> list[str]:
        strategic = behavior.strategic_patterns
        conversion = behavior.conversion_issues
        return [
            "Strategic and game-management patterns:",
            f"- development_delay_rate={strategic.development_delay_rate}. Meaning: qualifying development-delay events per analyzed games. Does not prove overall opening play is objectively strong or weak.",
            f"- king_safety_issues={strategic.king_safety_issues}. Meaning: detected king-safety events per analyzed games. Does not prove every king-safety decision is good or bad.",
            f"- center_control_issues={strategic.center_control_issues}. Meaning: detected center-control events per analyzed games. Does not prove complete opening understanding.",
            f"- won_positions_lost_rate={conversion.won_positions_lost_rate}. Meaning: rate of eligible winning positions later lost; use only when conversion is relevant.",
            f"- drawn_positions_lost_rate={conversion.drawn_positions_lost_rate}; eligible_drawn_games={conversion.drawn_positions_lost_eligible_games}. Meaning: drawn-position preservation signal only over eligible games.",
        ]

    def _trend_lines(self, profile: PlayerProfile) -> list[str]:
        if not profile.error_trend:
            return ["Trends: no dated error trend available."]
        recent = profile.error_trend[-6:]
        lines = ["Recent error trend:"]
        for day in recent:
            lines.append(
                f"- {day.date}: games={day.total_games}, avg_inaccuracy={day.avg_inaccuracy}, avg_mistake={day.avg_mistake}, avg_blunder={day.avg_blunder}"
            )
        return lines

    def _evidence_strength(self, confidence: float, count: int, games: int) -> str:
        if count < 3 or games < 2:
            return "limited evidence"
        if confidence >= 0.75 and count >= 5 and games >= 3:
            return "strong evidence"
        if confidence >= 0.5 and count >= 3:
            return "moderate evidence"
        return "early signal"

    def _event_severity(self, event) -> int:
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

    def _motif_balance_score(self, counter: Counter[str], games: int, severity: int) -> float:
        opportunities = counter["found"] + counter["missed"] + counter["allowed"]
        if opportunities == 0:
            return 0.0
        success_rate = counter["found"] / opportunities
        sample = min(opportunities / 8, 1.0)
        spread = min(games / 4, 1.0)
        severity_weight = min((severity / opportunities) / 600, 1.0)
        penalty = (counter["missed"] + counter["allowed"]) / opportunities
        return (0.45 * success_rate) + (0.25 * sample) + (0.2 * spread) + (0.1 * severity_weight) - (0.25 * penalty)

    def _tactical_data_quality(self, opportunities: int, games: int) -> str:
        if opportunities >= 8 and games >= 4:
            return "strong sample"
        if opportunities >= 4 and games >= 2:
            return "moderate sample"
        return "limited sample"
