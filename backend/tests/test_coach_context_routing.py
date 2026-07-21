from unittest import TestCase

from app.models.coach_schemas import CoachMessage
from app.services.coach_context import CoachContextBuilder


class CoachContextRoutingTests(TestCase):
    def setUp(self):
        self.builder = CoachContextBuilder()

    def test_lucena_is_general_chess_without_forced_player_context(self):
        self.assertEqual(
            self.builder.classify_question("What is the Lucena position?"),
            "general_chess_knowledge",
        )
        guidance = "\n".join(self.builder._category_guidance("general_chess_knowledge"))
        self.assertIn("Do not inject Player Model weaknesses", guidance)

    def test_work_on_is_player_specific(self):
        self.assertEqual(
            self.builder.classify_question("What should I work on?"),
            "player_specific_coaching",
        )

    def test_ruy_lopez_is_opening_discussion(self):
        self.assertEqual(
            self.builder.classify_question("I play the Ruy Lopez."),
            "opening_general_strategic_discussion",
        )

    def test_position_specific_question_gets_cautious_boundary(self):
        self.assertEqual(
            self.builder.classify_question("My opponent played Na5 and c5. What should I do?"),
            "position_specific_chess_discussion",
        )
        guidance = "\n".join(self.builder._category_guidance("position_specific_chess_discussion"))
        self.assertIn("Do not claim a move is objectively best", guidance)

    def test_non_chess_stays_non_chess(self):
        self.assertEqual(
            self.builder.classify_question("What's the weather today?"),
            "non_chess",
        )
        guidance = "\n".join(self.builder._category_guidance("non_chess"))
        self.assertIn("Do not add unrelated Player Model advice", guidance)

    def test_recent_context_notes_track_repetition_risks(self):
        notes = self.builder._recent_context_notes(
            [
                CoachMessage(role="assistant", content="Your middlegame errors suggest using a candidate-move checklist."),
                CoachMessage(role="user", content="What is the Lucena position?"),
            ]
        )
        self.assertIn("middlegame errors were already discussed recently", notes)
        self.assertIn("candidate-move checklist was already discussed recently", notes)
