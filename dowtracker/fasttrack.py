"""Minimal FastTrack API v2 client (https://support.fasttrack.net/api/docs).

Auth:  POST /auth with header x-api-key  ->  {"id_token": ..., "expires_in": 3600}
Data:  POST /data with Authorization: Bearer <id_token>
"""
from __future__ import annotations

import time

import requests

BASE_URL = "https://api.fasttrack.net/v2"
TIMEOUT = 30


class FastTrackError(Exception):
    """An error with a message that is safe to show to the user."""


class AuthError(FastTrackError):
    pass


class FastTrackClient:
    def __init__(self, api_key: str) -> None:
        self.api_key = (api_key or "").strip()
        self._token: str | None = None
        self._token_expires = 0.0
        self._session = requests.Session()

    # ------------------------------------------------------------ auth
    def authenticate(self) -> None:
        if not self.api_key:
            raise AuthError("No FastTrack API key has been entered.")
        try:
            r = self._session.post(
                f"{BASE_URL}/auth", headers={"x-api-key": self.api_key}, timeout=TIMEOUT
            )
        except requests.RequestException as e:
            raise FastTrackError("Couldn't reach FastTrack. Check the internet connection.") from e
        # An unknown key comes back as 400 "username and password required".
        if r.status_code in (400, 401, 403):
            raise AuthError("FastTrack rejected the API key.")
        if not r.ok:
            raise FastTrackError(f"FastTrack sign-in failed ({r.status_code}). {_message(r)}")
        body = r.json()
        token = body.get("id_token")
        if not token:
            raise AuthError("FastTrack didn't return a sign-in token.")
        self._token = token
        self._token_expires = time.time() + float(body.get("expires_in", 3600)) - 300

    def _headers(self) -> dict:
        if not self._token or time.time() >= self._token_expires:
            self.authenticate()
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def _post(self, path: str, payload: dict) -> dict:
        for attempt in range(2):
            try:
                r = self._session.post(
                    f"{BASE_URL}{path}", json=payload, headers=self._headers(), timeout=TIMEOUT
                )
            except requests.RequestException as e:
                raise FastTrackError("Couldn't reach FastTrack. Check the internet connection.") from e
            if r.status_code == 401 and attempt == 0:
                self._token = None  # token expired early; sign in again once
                continue
            if r.status_code in (401, 403):
                raise AuthError("FastTrack rejected the API key.")
            if r.status_code == 402:
                raise FastTrackError("The FastTrack account is out of API credits for this month.")
            if r.status_code == 429:
                raise FastTrackError("FastTrack is busy (too many requests). Try again in a minute.")
            if not r.ok:
                raise FastTrackError(f"FastTrack request failed ({r.status_code}). {_message(r)}")
            return r.json()
        raise AuthError("FastTrack rejected the API key.")

    # ------------------------------------------------------------ data
    def get_ohlc(self, tickers: list[str], start_date: str, end_date: str) -> dict:
        """Daily OHLC + unadjusted closes. Costs len(tickers) x 3 credits (<= 1 year)."""
        return self._post(
            "/data",
            {
                "assets": list(tickers),
                "include": ["ohlc", "prices_unadjusted"],
                "start_date": start_date,
                "end_date": end_date,
                "frequency": "daily",
                "advanced": {"latest_price_fill": "null"},
            },
        )


def _message(r: requests.Response) -> str:
    try:
        body = r.json()
        msg = body.get("message") or body.get("error") or ""
        return (msg if isinstance(msg, str) else str(msg))[:200]
    except (ValueError, AttributeError):
        return r.text[:200]
