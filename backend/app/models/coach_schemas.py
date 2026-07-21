from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


CoachRole = Literal["user", "assistant"]


class CoachMessage(BaseModel):
    role: CoachRole
    content: str = Field(..., min_length=1, max_length=4000)


class CoachChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[CoachMessage] = Field(default_factory=list, max_length=12)


class CoachChatResponse(BaseModel):
    message: str
