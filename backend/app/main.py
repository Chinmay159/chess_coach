from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from contextlib import asynccontextmanager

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
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze.router, tags=["analysis"])
app.include_router(games.router)
app.include_router(profile.router)
app.include_router(behavior.router)
app.include_router(coach.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
