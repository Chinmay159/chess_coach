from unittest import TestCase

from app.services.gemini_coach import SYSTEM_INSTRUCTION


class CoachQualityInstructionTests(TestCase):
    def test_concise_default_responses_are_required(self):
        self.assertIn("Usually use 1-3 short paragraphs", SYSTEM_INSTRUCTION)
        self.assertIn("Give 1-3 actionable suggestions", SYSTEM_INSTRUCTION)
        self.assertIn("Answer directly first", SYSTEM_INSTRUCTION)

    def test_followups_expand_without_repeating(self):
        self.assertIn("Avoid repeating the previous response in follow-ups", SYSTEM_INSTRUCTION)
        self.assertIn("focus on expanding the previous", SYSTEM_INSTRUCTION)

    def test_unsupported_causal_and_psychological_claims_are_blocked(self):
        self.assertIn("Do not present correlation as proven causation", SYSTEM_INSTRUCTION)
        self.assertIn("Do not infer psychology", SYSTEM_INSTRUCTION)
        self.assertIn("may", SYSTEM_INSTRUCTION)
        self.assertIn("could", SYSTEM_INSTRUCTION)
        self.assertIn("suggests", SYSTEM_INSTRUCTION)

    def test_established_evidence_is_prioritized_over_emerging(self):
        self.assertIn("Prioritize established/high-confidence weaknesses first", SYSTEM_INSTRUCTION)
        self.assertIn("Use emerging patterns only as cautious secondary evidence", SYSTEM_INSTRUCTION)

    def test_internal_scores_and_perfection_language_are_blocked(self):
        self.assertIn("Do not expose raw backend confidence scores", SYSTEM_INSTRUCTION)
        self.assertIn("Never call finite evidence perfect", SYSTEM_INSTRUCTION)
        self.assertIn("Absence of detected", SYSTEM_INSTRUCTION)

    def test_tactical_comparison_followups_are_direct(self):
        self.assertIn("Really? I thought it'd be my forks", SYSTEM_INSTRUCTION)
        self.assertIn("compare the found/missed/allowed evidence", SYSTEM_INSTRUCTION)

    def test_category_guidance_preserves_general_and_non_chess_boundaries(self):
        self.assertIn("If the question category says general chess knowledge", SYSTEM_INSTRUCTION)
        self.assertIn("If it says non-chess", SYSTEM_INSTRUCTION)
        self.assertIn("position-specific chess", SYSTEM_INSTRUCTION)
