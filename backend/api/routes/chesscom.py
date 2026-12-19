"""FastAPI routes for Chess.com's read-only Published-Data API."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime, timezone

from backend.integrations.chesscom import ChessComError, ChessComService
from backend.models import (
    ChessComGameSchema,
    ChessComGamesResponse,
    ChessComProfileSchema,
    ChessComStatsSchema,
)


router = APIRouter(prefix="/chesscom", tags=["Chess.com"])
service = ChessComService()


class SyncRequest(BaseModel):
    username: str
    limit: int | None = None
    year: int | None = None
    month: int | None = None
    force_refresh: bool = False


def _statistics(games):
    wins = sum(1 for game in games if game.player_result == "win")
    losses = sum(1 for game in games if game.player_result == "loss")
    draws = sum(1 for game in games if game.player_result == "draw")
    unknown = sum(1 for game in games if game.player_result == "unknown")
    denominator = wins + losses + draws
    win_rate = round((wins / denominator) * 100.0, 1) if denominator else None
    return ChessComStatsSchema(
        wins=wins,
        losses=losses,
        draws=draws,
        unknown=unknown,
        win_rate=win_rate,
    )


@router.get("/profile/{username}", response_model=ChessComProfileSchema)
def validate_profile(username: str):
    try:
        return service.validate_profile(username)
    except ChessComError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))


@router.get("/stats/{username}")
def get_player_stats(username: str, force_refresh: bool = False):
    try:
        return service.player_stats(username, force_refresh)
    except ChessComError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))


@router.get("/games/{username}", response_model=ChessComGamesResponse)
def get_recent_games(
    username: str,
    limit: int | None = None,
    force_refresh: bool = False,
    year: int | None = None,
    month: int | None = None,
):
    try:
        profile, games, archived_count, resolved_year, resolved_month, cache_hit = service.recent_games(
            username, limit, force_refresh, year, month
        )
        stats = _statistics(games)
        return ChessComGamesResponse(
            username=profile.username,
            profile=profile,
            games=games,
            synced_count=len(games),
            archived_count=archived_count,
            cache_hit=cache_hit,
            year=resolved_year,
            month=resolved_month,
            stats=stats,
        )
    except ChessComError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))


@router.get("/games/{username}/year/{year}", response_model=ChessComGamesResponse)
def get_year_games(username: str, year: int, force_refresh: bool = False):
    try:
        profile, games, archived_count, cache_hit = service.year_games(
            username, year, force_refresh=force_refresh
        )
        stats = _statistics(games)
        return ChessComGamesResponse(
            username=profile.username,
            profile=profile,
            games=games,
            synced_count=len(games),
            archived_count=archived_count,
            cache_hit=cache_hit,
            year=year,
            month=None,
            stats=stats,
        )
    except ChessComError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))


@router.post("/sync", response_model=ChessComGamesResponse)
def sync_games(request: SyncRequest):
    try:
        profile, games, archived_count, resolved_year, resolved_month, cache_hit = service.recent_games(
            request.username,
            request.limit,
            force_refresh=request.force_refresh,
            year=request.year,
            month=request.month,
        )
        stats = _statistics(games)
        return ChessComGamesResponse(
            username=profile.username,
            profile=profile,
            games=games,
            synced_count=len(games),
            archived_count=archived_count,
            cache_hit=cache_hit,
            year=resolved_year,
            month=resolved_month,
            stats=stats,
        )
    except ChessComError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))


@router.get("/game/{uuid}", response_model=ChessComGameSchema)
def get_game(uuid: str):
    game = service.get_game(uuid)
    if not game:
        raise HTTPException(status_code=404, detail="This game is not in the recent synchronized cache.")
    return game
