"""Fetch tests use httpx.MockTransport: no network, same result every run (decision D6)."""

import httpx
import pytest

from fpl_assistant.collector.fetch import BASE_URL, FetchError, FplClient


def client_with(responses: list[httpx.Response | Exception]) -> tuple[FplClient, list[str]]:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    return FplClient(http=http, retries=3, sleep=lambda _: None), calls


def test_success_returns_json():
    client, calls = client_with([httpx.Response(200, json={"elements": []})])
    assert client.bootstrap() == {"elements": []}
    assert calls == [BASE_URL + "bootstrap-static/"]


def test_server_error_is_retried_then_succeeds():
    client, calls = client_with([httpx.Response(503), httpx.Response(200, json={"ok": 1})])
    assert client.bootstrap() == {"ok": 1}
    assert len(calls) == 2


def test_network_error_is_retried():
    client, calls = client_with([httpx.ConnectError("down"), httpx.Response(200, json={"ok": 1})])
    assert client.bootstrap() == {"ok": 1}
    assert len(calls) == 2


def test_not_found_stops_immediately():
    client, calls = client_with([httpx.Response(404)])
    with pytest.raises(FetchError, match="HTTP 404"):
        client.bootstrap()
    assert len(calls) == 1


def test_gives_up_after_all_retries():
    client, calls = client_with([httpx.Response(503)] * 3)
    with pytest.raises(FetchError, match="after 3 attempts"):
        client.bootstrap()
    assert len(calls) == 3


def test_fixtures_passes_gameweek_as_query():
    client, calls = client_with([httpx.Response(200, json=[])])
    client.fixtures(7)
    assert calls == [BASE_URL + "fixtures/?event=7"]
