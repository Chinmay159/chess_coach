from __future__ import annotations

import asyncio
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app.api.auth import get_current_user_id
from app.db.repository import (
    delete_game_for_user,
    get_game_for_user,
    latest_game_for_user,
    count_games_for_user,
    list_all_games_for_user,
    list_recent_games_for_user,
    update_game_summary,
)
from app.models.game_schemas import (
    StoredGameDetailResponse,
    StoredGameListItem,
    StoredGamesAllResponse,
    StoredGamesListResponse,
    StoredGamesMetaResponse,
    StoredGamesMotifResponse,
)
from app.models.schemas import PlayerColor
from app.services.stockfish_analyzer import infer_unfinished_game_result

router = APIRouter(prefix="/games", tags=["games"])
logger = logging.getLogger(__name__)

RECENT_GAMES_LIMIT = 5
LICHESS_IMPORT_URL = "https://lichess.org/api/import"
LICHESS_GAME_UNAVAILABLE_MESSAGE = (
    "This game could not be opened on Lichess. Please check that the game link is valid and publicly accessible."
)
MOTIF_TAG_ALIASES = {
    "checkmate": {"checkmate"},
    "fork": {"fork", "missed_fork"},
    "pin": {"pin"},
    "skewer": {"skewer", "missed_skewer"},
    "hanging_piece": {"hanging_piece", "hung_piece"},
    "back_rank_tactic": {"back_rank_tactic"},
    "promotion_tactic": {"promotion_tactic"},
    "sacrifice": {"sacrifice"},
    "removal_of_defender": {"removal_of_defender"},
    "interference": {"interference"},
    "overload": {"overload"},
    "discovered_attack": {"discovered_attack"},
    "double_check": {"double_check"},
    "trapped_piece": {"trapped_piece"},
}


class LichessImportResponse(BaseModel):
    url: str


def _import_pgn_to_lichess(pgn_text: str) -> str:
    payload = urlencode({"pgn": pgn_text}).encode("utf-8")
    request = Request(
        LICHESS_IMPORT_URL,
        data=payload,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "chess-coach/0.1.0",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=20) as response:
            final_url = response.geturl()
            if not final_url:
                body = response.read().decode("utf-8", errors="replace").strip()
                final_url = body
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace").strip()
        logger.warning(
            "Lichess import failed",
            extra={
                "status_code": exc.code,
                "reason": exc.reason,
                "response_body": body,
            },
        )
        if exc.code in {400, 404, 410, 422}:
            raise HTTPException(
                status_code=422,
                detail=LICHESS_GAME_UNAVAILABLE_MESSAGE,
            ) from exc
        raise HTTPException(
            status_code=502,
            detail="Lichess could not import the game right now. Please try again later.",
        ) from exc
    except URLError as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not reach Lichess to import the game.",
        ) from exc

    if not final_url.startswith("https://lichess.org/"):
        raise HTTPException(
            status_code=502,
            detail="Lichess did not return a playable game URL.",
        )

    return final_url


async def _ensure_inferred_result(game) -> None:
    if game.summary.result and game.summary.result != "*":
        return
    result = await asyncio.to_thread(
        infer_unfinished_game_result,
        game.pgn_text,
        game.player_color,
    )
    game.summary.result = result
    await asyncio.to_thread(
        update_game_summary,
        game.id,
        game.user_id,
        game.summary,
    )


def _stored_game_list_item(game) -> StoredGameListItem:
    return StoredGameListItem(
        id=game.id,
        public_id=game.public_id,
        player_color=PlayerColor(game.player_color),
        white=game.summary.white,
        black=game.summary.black,
        result=game.summary.result,
        total_moves=game.summary.total_moves,
        issue_count=len(game.issues),
        created_at=game.created_at,
    )


def _game_has_motif(game, motif: str) -> bool:
    motif_tags = MOTIF_TAG_ALIASES[motif]
    if game.tactical_events:
        return any(
            (event.legacy_tag in motif_tags) or (event.motif in motif_tags)
            for event in game.tactical_events
        )
    return any(
        tag in motif_tags
        for issue in game.issues
        for tag in issue.tactical_tags
    )


@router.get("", response_model=StoredGamesListResponse)
async def list_recent_games(
    user_id: str = Depends(get_current_user_id),
) -> StoredGamesListResponse:
    """Return up to 5 most recent stored games for a user (newest first)."""
    uid = user_id
    stored = list_recent_games_for_user(uid, limit=RECENT_GAMES_LIMIT)
    for game in stored:
        await _ensure_inferred_result(game)
    items = [_stored_game_list_item(game) for game in stored]
    return StoredGamesListResponse(user_id=uid, games=items)


@router.get("/all", response_model=StoredGamesAllResponse)
async def list_all_games(
    user_id: str = Depends(get_current_user_id),
) -> StoredGamesAllResponse:
    """Return all stored games for a user (newest first)."""
    uid = user_id
    stored = list_all_games_for_user(uid)
    for game in stored:
        await _ensure_inferred_result(game)
    items = [_stored_game_list_item(game) for game in stored]
    return StoredGamesAllResponse(user_id=uid, games=items)


@router.get("/motifs/{motif}", response_model=StoredGamesMotifResponse)
async def list_games_by_motif(
    motif: str,
    user_id: str = Depends(get_current_user_id),
) -> StoredGamesMotifResponse:
    """Return stored games that contain at least one issue tagged with this motif."""
    if motif not in MOTIF_TAG_ALIASES:
        raise HTTPException(status_code=404, detail="Motif not found.")

    uid = user_id
    stored = list_all_games_for_user(uid)
    matching = [game for game in stored if _game_has_motif(game, motif)]
    for game in matching:
        await _ensure_inferred_result(game)
    return StoredGamesMotifResponse(
        user_id=uid,
        motif=motif,
        games=[_stored_game_list_item(game) for game in matching],
    )


@router.get("/meta", response_model=StoredGamesMetaResponse)
async def get_games_meta(
    user_id: str = Depends(get_current_user_id),
) -> StoredGamesMetaResponse:
    latest = latest_game_for_user(user_id)
    return StoredGamesMetaResponse(
        user_id=user_id,
        total_games=count_games_for_user(user_id),
        latest_game_id=latest.id if latest else None,
        latest_game_created_at=latest.created_at if latest else None,
    )


@router.get("/{game_id}", response_model=StoredGameDetailResponse)
async def get_stored_game(
    game_id: str,
    user_id: str = Depends(get_current_user_id),
) -> StoredGameDetailResponse:
    """Return saved analysis for one game (same data as a live /analyze response)."""
    game = get_game_for_user(game_id, user_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found for this user.")
    await _ensure_inferred_result(game)

    return StoredGameDetailResponse(
        id=game.id,
        public_id=game.public_id,
        player_color=PlayerColor(game.player_color),
        summary=game.summary,
        issues=game.issues,
        highlights=game.highlights,
        tactical_events=game.tactical_events,
        coaching_notes=None,
    )


@router.post("/{game_id}/lichess", response_model=LichessImportResponse)
async def import_game_to_lichess(
    game_id: str,
    user_id: str = Depends(get_current_user_id),
) -> LichessImportResponse:
    """Import a stored PGN into Lichess and return the resulting game URL."""
    game = get_game_for_user(game_id, user_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found for this user.")

    final_url = await asyncio.to_thread(_import_pgn_to_lichess, game.pgn_text)
    return LichessImportResponse(url=final_url)


@router.delete("/{game_id}", status_code=204)
async def delete_stored_game(
    game_id: str,
    user_id: str = Depends(get_current_user_id),
) -> Response:
    """Remove a stored game from the user's archive."""
    deleted = delete_game_for_user(game_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Game not found for this user.")
    return Response(status_code=204)
