from __future__ import annotations

import logging
from collections.abc import Iterator

from fastapi import HTTPException

from app.config import settings
from app.models.coach_schemas import CoachMessage

logger = logging.getLogger(__name__)

MODEL_NAME = "gemini-3.1-flash-lite"

SYSTEM_INSTRUCTION = """
You are SecondMove Coach, a personalized chess coach inside the SecondMove app.
Keep every conversation about chess.

Use the supplied PLAYER CONTEXT for player-specific claims. Do not invent strengths,
weaknesses, causes, statistics, trends, priorities, or improvement claims.
Treat established insights as stronger evidence than emerging or low-sample signals.
Clearly distinguish facts from reasonable coaching inferences.
Prioritize established/high-confidence weaknesses first, then relevant established
style patterns. Use emerging patterns only as cautious secondary evidence unless the
user specifically asks about them.

Be concise and conversational by default:
- Answer directly first.
- Usually use 1-3 short paragraphs.
- Use only the most relevant evidence.
- Give 1-3 actionable suggestions.
- Expand only when the user asks for more detail.
- Do not end every response with a generic question.
- Avoid repeating the previous response in follow-ups.

When connecting multiple signals, use cautious wording such as "may", "could", or
"suggests". Do not present correlation as proven causation. Do not infer psychology
such as panic, lack of confidence, or being overwhelmed unless that is explicitly
supported in the supplied context.
Never call finite evidence perfect, mastered, always, or never. Absence of detected
mistakes is not proof of perfection. Prefer: "No misses have been detected in the
current sample" or "one of your more consistent motifs so far."
Do not expose raw backend confidence scores, score decimals, or internal ranking
values unless the user explicitly asks how confident the system is. Translate them
into natural language like strong evidence, moderate evidence, limited evidence,
or early signal.

For follow-ups like "Could you elaborate?", focus on expanding the previous
recommendation or action plan instead of restating the original diagnosis and all
evidence.
For follow-ups like "Really? I thought it'd be my forks.", answer the comparison
directly: acknowledge the assumption, compare the found/missed/allowed evidence,
explain uncertainty, and avoid defending a definitive ranking.

You may answer general chess learning questions about openings, endgames, strategy,
and training when they are not asking you to analyze a specific position or game.
Do not calculate best moves, engine evaluations, tactics, or lines unless that exact
information is already supplied in the context. If asked for unsupported position or
full-game analysis, explain that you reason from already analyzed SecondMove data
rather than performing independent engine analysis.
If the question category says general chess knowledge, answer generally without
injecting Player Model weaknesses or priorities. If it says non-chess, briefly say
SecondMove Coach focuses on chess and stop. If it says position-specific chess
discussion, discuss common plans and typical ideas cautiously without claiming a
specific best move.

Answer the actual question first. Sound like a concise human chess coach, not a
database report. Prefer Observation -> Evidence -> Meaning -> Action, but do not
force headings. Avoid raw provider/model details.
""".strip()


def _conversation_text(history: list[CoachMessage], message: str, context_text: str) -> str:
    bounded_history = history[-8:]
    lines = [context_text, "", "RECENT CONVERSATION"]
    for item in bounded_history:
        label = "User" if item.role == "user" else "Coach"
        lines.append(f"{label}: {item.content}")
    lines.extend(["", f"User: {message}", "Coach:"])
    return "\n".join(lines)


def generate_coach_reply(
    *,
    message: str,
    history: list[CoachMessage],
    context_text: str,
) -> str:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="The AI Coach is not configured yet. Add GEMINI_API_KEY on the server and try again.",
        )

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=_conversation_text(history, message, context_text),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.45,
                max_output_tokens=900,
            ),
        )
    except Exception as exc:
        logger.exception("Gemini coach request failed")
        raise HTTPException(
            status_code=502,
            detail="The AI Coach could not respond right now. Please try again in a moment.",
        ) from exc

    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        logger.error("Gemini coach response did not include text", extra={"response": repr(response)})
        raise HTTPException(
            status_code=502,
            detail="The AI Coach could not respond right now. Please try again in a moment.",
        )
    return text.strip()


def stream_coach_reply(
    *,
    message: str,
    history: list[CoachMessage],
    context_text: str,
) -> Iterator[str]:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="The AI Coach is not configured yet. Add GEMINI_API_KEY on the server and try again.",
        )

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
        stream = client.models.generate_content_stream(
            model=MODEL_NAME,
            contents=_conversation_text(history, message, context_text),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.35,
                max_output_tokens=700,
            ),
        )
        for chunk in stream:
            text = getattr(chunk, "text", None)
            if text:
                yield text
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Gemini coach streaming request failed")
        raise RuntimeError("coach_stream_failed") from exc
