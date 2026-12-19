"""Read-only client for Chess.com's published player-data API."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from backend.models import (
    ChessComGameSchema,
    ChessComPlayerSchema,
    ChessComProfileSchema,
)


USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,24}$")
BASE_URL = "https://api.chess.com/pub"


class ChessComError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


class ChessComService:
    def __init__(self) -> None:
        contact = os.getenv("CHESSLYSIS_CONTACT", "").strip()
        app_name = os.getenv("CHESSLYSIS_USER_AGENT", "Chesslysis")
        self.user_agent = f"{app_name}/1.0" + (f" ({contact})" if contact else "")
        self.profile_cache: Dict[str, Tuple[float, ChessComProfileSchema, Dict[str, str]]] = {}
        self.archive_cache: Dict[str, Tuple[float, Dict]] = {}
        self.game_cache: Dict[str, ChessComGameSchema] = {}
        self.month_cache_ttl = 300

    @staticmethod
    def normalize_username(username: str) -> str:
        normalized = username.strip().lower()
        if not USERNAME_RE.fullmatch(normalized):
            raise ChessComError("Enter a valid Chess.com username.", 400)
        return normalized

    def _get_json(
        self,
        path: str,
        cache_key: Optional[str] = None,
        cache_ttl: int = 300,
        force_refresh: bool = False,
    ) -> Tuple[Dict, bool]:
        now = time.time()
        if cache_key and not force_refresh:
            cached = self.archive_cache.get(cache_key)
            if cached and now - cached[0] < cache_ttl:
                return cached[1], True
            profile_cached = self.profile_cache.get(cache_key)
            if profile_cached and now - profile_cached[0] < cache_ttl:
                return profile_cached[1].model_dump(), True

        headers = {"Accept": "application/json", "User-Agent": self.user_agent}
        request = urllib.request.Request(f"{BASE_URL}{path}", headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ChessComError("Chess.com returned an invalid response.", 502)
                if cache_key:
                    self.archive_cache[cache_key] = (time.time(), payload)
                return payload, False
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise ChessComError("This Chess.com profile was not found.", 404)
            if exc.code == 429:
                raise ChessComError("Chess.com is rate limiting requests. Please try again shortly.", 429)
            raise ChessComError("Chess.com is temporarily unavailable.", exc.code if exc.code < 600 else 502)
        except (urllib.error.URLError, TimeoutError):
            raise ChessComError("Chess.com did not respond in time.", 504)
        except json.JSONDecodeError:
            raise ChessComError("Chess.com returned malformed game data.", 502)

    def validate_profile(self, username: str, force_refresh: bool = False) -> ChessComProfileSchema:
        normalized = self.normalize_username(username)
        cached = self.profile_cache.get(normalized)
        if cached and not force_refresh and time.time() - cached[0] < 900:
            return cached[1]

        payload, _ = self._get_json(f"/player/{normalized}", cache_key=normalized, cache_ttl=900, force_refresh=force_refresh)
        country = payload.get("country")
        if isinstance(country, str):
            country = country.rstrip("/").split("/")[-1].upper()
        profile = ChessComProfileSchema(
            username=payload.get("username", normalized).lower(),
            name=payload.get("name"),
            avatar=payload.get("avatar"),
            title=payload.get("title"),
            country=country,
            location=payload.get("location"),
            followers=int(payload.get("followers") or 0),
            joined=payload.get("joined"),
            last_online=payload.get("last_online"),
            is_streamer=bool(payload.get("is_streamer", False)),
            url=payload.get("url"),
        )
        self.profile_cache[normalized] = (time.time(), profile, {})
        return profile

    def _get_archives(self, username: str, force_refresh: bool = False) -> List[str]:
        payload, _ = self._get_json(
            f"/player/{username}/games/archives",
            cache_key=f"archives:{username}",
            cache_ttl=900,
            force_refresh=force_refresh,
        )
        archives = payload.get("archives")
        if not isinstance(archives, list):
            raise ChessComError("Chess.com archive metadata is unavailable.", 502)
        return [url for url in archives if isinstance(url, str) and url.startswith("https://api.chess.com/pub/player/")]

    def player_stats(self, username: str, force_refresh: bool = False) -> Dict:
        normalized = self.normalize_username(username)
        payload, _ = self._get_json(
            f"/player/{normalized}/stats",
            cache_key=f"stats:{normalized}",
            force_refresh=force_refresh,
        )
        return {
            mode: payload[f"chess_{mode}"]
            for mode in ("bullet", "blitz", "rapid", "daily")
            if isinstance(payload.get(f"chess_{mode}"), dict)
        }

    def _opening_from_pgn(self, pgn: str) -> Tuple[Optional[str], Optional[str]]:
        opening_name = None
        opening_eco = None
        eco_url = None
        for line in pgn.splitlines():
            if line.startswith("[ECOUrl "):
                match = re.search(r'"([^"]*)"', line)
                if match:
                    eco_url = match.group(1)
                    opening_name = self._opening_name_from_eco_url(eco_url)
            if line.startswith("[Opening "):
                opening_name = line.split('"', 2)[1] if line.count('"') >= 2 else None
            if line.startswith("[ECO "):
                opening_eco = line.split('"', 2)[1] if line.count('"') >= 2 else None
        if eco_url:
            opening_name = opening_name or self._opening_name_from_eco_url(eco_url)
        return opening_name, opening_eco

    def _pgn_result(self, pgn: str) -> Optional[str]:
        for line in pgn.splitlines():
            if line.startswith("[Result "):
                match = re.search(r'"([^"]*)"', line)
                if match:
                    return match.group(1)
        return None

    def _opening_name_from_eco_url(self, eco_url: str) -> Optional[str]:
        slug = eco_url.rstrip("/").split("/")[-1]
        if not slug:
            return None
        if slug == "Queens-Gambit-Accepted-Rosenthal-Variation":
            return "Queen's Gambit Accepted: Rosenthal Variation"
        base = re.split(r"-\d+(?:\.{3}|[A-Za-z])|-\d+$", slug, maxsplit=1)[0]
        words = base.replace("-", " ").replace("3...", " ")
        title_words = []
        for word in words.split():
            lowered = word.lower()
            if lowered in ("a", "the", "of", "and", "vs"):
                title_words.append(lowered)
            elif lowered == "kings":
                title_words.append("King's")
            elif lowered == "queens":
                title_words.append("Queen's")
            else:
                title_words.append(word.capitalize())
        return " ".join(title_words)

    def _monthly_archive(
        self,
        username: str,
        year: int,
        month: int,
        force_refresh: bool = False,
    ) -> Tuple[List[Dict], bool]:
        if month < 1 or month > 12:
            raise ChessComError("Month must be between 1 and 12.", 400)
        if year < 2005 or year > datetime.now(timezone.utc).year + 1:
            raise ChessComError("Invalid archive year.", 400)

        month_text = f"{month:02d}"
        cache_key = f"month:{username}:{year}:{month_text}"
        now = time.time()
        if not force_refresh:
            cached = self.archive_cache.get(cache_key)
            if cached and now - cached[0] < self.month_cache_ttl:
                return cached[1].get("games", []), True

        path = f"/player/{username}/games/{year}/{month_text}"
        headers = {"Accept": "application/json", "User-Agent": self.user_agent}
        request = urllib.request.Request(f"{BASE_URL}{path}", headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                empty = {"games": []}
                self.archive_cache[cache_key] = (time.time(), empty)
                return [], True
            if exc.code == 429:
                raise ChessComError("Chess.com is rate limiting requests. Please try again shortly.", 429)
            raise ChessComError("Chess.com is temporarily unavailable.", exc.code if exc.code < 600 else 502)
        except (urllib.error.URLError, TimeoutError):
            raise ChessComError("Chess.com did not respond in time.", 504)
        except json.JSONDecodeError:
            raise ChessComError("Chess.com returned malformed game data.", 502)

        if not isinstance(payload, dict) or not isinstance(payload.get("games"), list):
            raise ChessComError("Chess.com returned malformed monthly archive data.", 502)
        games = [game for game in payload["games"] if isinstance(game, dict)]
        self.archive_cache[cache_key] = (time.time(), {"games": games})
        return games, False

    def _normalize_game(self, raw: Dict, username: str) -> ChessComGameSchema:
        white = raw.get("white") or {}
        black = raw.get("black") or {}
        pgn = raw.get("pgn") if isinstance(raw.get("pgn"), str) else None
        opening_name, opening_eco = self._opening_from_pgn(pgn or "")
        eco_url = raw.get("eco")
        if not opening_eco and isinstance(eco_url, str) and re.fullmatch(r"[A-E]\d{2}", eco_url, re.IGNORECASE):
            opening_eco = eco_url.upper()
        if not opening_name and isinstance(eco_url, str) and "/" in eco_url:
            opening_name = self._opening_name_from_eco_url(eco_url)

        url = raw.get("url")
        uuid = raw.get("uuid")
        if not uuid:
            source = f"{url or ''}|{pgn or ''}"
            uuid = hashlib.sha256(source.encode("utf-8")).hexdigest()[:32]

        winner = raw.get("winner")
        white_username = white.get("username")
        black_username = black.get("username")
        white_result = white.get("result")
        black_result = black.get("result")
        if not winner:
            if isinstance(white_result, str) and white_result.lower() in ("win", "won"):
                winner = "white"
            elif isinstance(black_result, str) and black_result.lower() in ("win", "won"):
                winner = "black"
        if winner not in ("white", "black"):
            winner = None
        own_is_white = isinstance(white_username, str) and white_username.lower() == username.lower()
        own_is_black = isinstance(black_username, str) and black_username.lower() == username.lower()
        player_color: Optional[str] = None
        relative = "unknown"
        if own_is_white or own_is_black:
            player_color = "white" if own_is_white else "black"
            own_side = "white" if own_is_white else "black"
            own_result = (white if own_is_white else black).get("result")
            if isinstance(own_result, str):
                own_result = own_result.lower()
                if own_result in ("win", "won"):
                    relative = "win"
                elif own_result in ("checkmated", "resigned", "timeout", "abandoned", "losing", "loss", "lose", "kingofthehill", "threecheck", "bughousepartnerlose"):
                    relative = "loss"
                elif own_result in ("agreed", "stalemate", "repetition", "insufficient", "50move", "draw", "timevsinsufficient"):
                    relative = "draw"
                else:
                    relative = "unknown"
            elif winner:
                relative = "win" if winner == own_side else "loss"
            else:
                relative = "unknown"

        result = raw.get("result") or self._pgn_result(pgn or "")
        if relative == "unknown" and player_color:
            if result == "1/2-1/2":
                relative = "draw"
            elif winner or result in ("1-0", "0-1"):
                winner = winner or ("white" if result == "1-0" else "black")
                relative = "win" if winner == player_color else "loss"

        game = ChessComGameSchema(
            uuid=str(uuid),
            url=str(url or ""),
            pgn=pgn,
            fen=raw.get("fen") if isinstance(raw.get("fen"), str) else None,
            white=ChessComPlayerSchema(
                username=str(white_username or ""),
                rating=white.get("rating") if isinstance(white.get("rating"), int) else None,
            ),
            black=ChessComPlayerSchema(
                username=str(black_username or ""),
                rating=black.get("rating") if isinstance(black.get("rating"), int) else None,
            ),
            player_color=player_color,
            player_result=relative,
            result=result,
            winner=winner,
            time_control=raw.get("time_control"),
            time_class=raw.get("time_class"),
            rules=raw.get("rules"),
            rated=bool(raw.get("rated", False)),
            opening_name=opening_name,
            eco=opening_eco,
            end_time=raw.get("end_time"),
        )
        self.game_cache[game.uuid] = game
        return game

    def recent_games(
        self,
        username: str,
        limit: Optional[int] = None,
        force_refresh: bool = False,
        year: Optional[int] = None,
        month: Optional[int] = None,
    ) -> Tuple[ChessComProfileSchema, List[ChessComGameSchema], int, int, int, bool]:
        normalized = self.normalize_username(username)
        profile = self.validate_profile(normalized, force_refresh=force_refresh)
        now = datetime.now(timezone.utc)
        requested_year = year if year is not None else now.year
        requested_month = month if month is not None else now.month
        raw_games, cache_hit = self._monthly_archive(
            normalized,
            requested_year,
            requested_month,
            force_refresh=force_refresh,
        )
        games: List[ChessComGameSchema] = []
        seen: set[str] = set()
        for raw in raw_games:
            game = self._normalize_game(raw, normalized)
            if game.uuid in seen:
                continue
            seen.add(game.uuid)
            games.append(game)
        games.sort(key=lambda g: g.end_time or 0, reverse=True)
        limited_games = games if limit is None else games[:max(1, limit)]
        return profile, limited_games, len(raw_games), requested_year, requested_month, cache_hit

    def year_games(
        self,
        username: str,
        year: int,
        force_refresh: bool = False,
    ) -> Tuple[ChessComProfileSchema, List[ChessComGameSchema], int, bool]:
        if year < 2005 or year > datetime.now(timezone.utc).year + 1:
            raise ChessComError("Invalid archive year.", 400)

        normalized = self.normalize_username(username)
        profile = self.validate_profile(normalized, force_refresh=force_refresh)
        archives = self._get_archives(normalized, force_refresh=force_refresh)

        months: List[int] = []
        year_suffix = re.compile(rf"/games/{year}/(\d{{2}})$")
        for url in archives:
            match = year_suffix.search(url)
            if match:
                month_num = int(match.group(1))
                if 1 <= month_num <= 12 and month_num not in months:
                    months.append(month_num)
        months.sort()

        if not months:
            return profile, [], 0, True

        def fetch_month(m: int) -> Tuple[List[Dict], bool]:
            return self._monthly_archive(normalized, year, m, force_refresh=force_refresh)

        if len(months) == 1:
            month_results = [fetch_month(months[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(4, len(months))) as executor:
                month_results = list(executor.map(fetch_month, months))

        games: List[ChessComGameSchema] = []
        seen: set[str] = set()
        total_raw = 0
        all_cached = True
        for raw_games, cache_hit in month_results:
            total_raw += len(raw_games)
            all_cached = all_cached and cache_hit
            for raw in raw_games:
                game = self._normalize_game(raw, normalized)
                if game.uuid in seen:
                    continue
                seen.add(game.uuid)
                games.append(game.model_copy(update={"pgn": None, "fen": None}))

        games.sort(key=lambda g: g.end_time or 0, reverse=True)
        return profile, games, total_raw, all_cached

    def get_game(self, uuid: str) -> Optional[ChessComGameSchema]:
        return self.game_cache.get(uuid)
