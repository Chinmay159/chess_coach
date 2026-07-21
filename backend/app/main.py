from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, Union

from app.api.routes import analyze, behavior, coach, games, profile
from app.config import settings
from app.db.database import init_db

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Chess Coach API",
    description="Analyzes PGN files with Stockfish and returns move-level feedback.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response

app.include_router(analyze.router, tags=["analysis"])
app.include_router(games.router)
app.include_router(profile.router)
app.include_router(behavior.router)
app.include_router(coach.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/stockfish")
async def stockfish_health() -> Dict[str, Union[str, bool]]:
    resolved_path = settings.resolved_stockfish_path
    return {
        "configured_path": settings.stockfish_path,
        "resolved_path": resolved_path,
        "exists": Path(resolved_path).exists(),
    }
