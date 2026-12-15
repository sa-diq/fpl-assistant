"""Fetches JSON from FPL's public API with timeouts and retries (decision D12).

Retries cover problems that usually pass: network errors, rate limiting (429) and server
errors (5xx). Other 4xx responses stop at once, because repeating them will not help.
"""

import time
from collections.abc import Callable
from typing import Any, Self

import httpx

BASE_URL = "https://fantasy.premierleague.com/api/"
USER_AGENT = "fpl-assistant-collector/0.1 (personal research project)"
TIMEOUT_S = 30.0


class FetchError(Exception):
    """FPL could not be reached, or answered with an error that retrying will not fix."""


class FplClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        retries: int = 3,
        backoff_s: float = 5.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._http = http or httpx.Client(
            base_url=BASE_URL,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=TIMEOUT_S,
            follow_redirects=True,
        )
        self._retries = retries
        self._backoff_s = backoff_s
        self._sleep = sleep

    def bootstrap(self) -> dict[str, Any]:
        return self.get_json("bootstrap-static/")

    def live(self, gameweek: int) -> dict[str, Any]:
        return self.get_json(f"event/{gameweek}/live/")

    def fixtures(self, gameweek: int) -> list[dict[str, Any]]:
        return self.get_json("fixtures/", params={"event": gameweek})

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        last_problem = "no attempt made"
        for attempt in range(1, self._retries + 1):
            try:
                response = self._http.get(path, params=params)
            except httpx.TransportError as error:
                last_problem = f"{type(error).__name__}: {error}"
            else:
                if response.status_code == 200:
                    return response.json()
                if response.status_code != 429 and response.status_code < 500:
                    raise FetchError(f"HTTP {response.status_code} for {path}")
                last_problem = f"HTTP {response.status_code}"
            if attempt < self._retries:
                self._sleep(self._backoff_s * attempt)
        raise FetchError(f"{path} failed after {self._retries} attempts ({last_problem})")

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
