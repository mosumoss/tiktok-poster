import json
from pathlib import Path

import pytest

from tiktok_poster.config import Config


@pytest.fixture
def video_file(tmp_path: Path) -> Path:
    path = tmp_path / "sample.mp4"
    path.write_bytes(b"\x00" * 1024)
    return path


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(
        adapter_order=("official", "browser"),
        client_key="key",
        client_secret="secret",
        refresh_token="refresh-0",
        token_file=tmp_path / "var" / "tokens.json",
        cookies_file=tmp_path / "cookies.txt",
        api_base="https://api.example.com",
    )


class FakeResponse:
    def __init__(self, status_code: int = 200, body: dict | None = None):
        self.status_code = status_code
        self._body = body
        self.text = json.dumps(body) if body is not None else ""

    def json(self) -> dict:
        if self._body is None:
            raise ValueError("no json body")
        return self._body


class FakeSession:
    """requests.Session互換のスタブ。responsesキューを順に返し、呼び出しを記録する。"""

    def __init__(self, responses: list[FakeResponse]):
        self.responses = list(responses)
        self.calls: list[tuple[str, str, dict]] = []

    def post(self, url: str, **kwargs) -> FakeResponse:
        self.calls.append(("POST", url, kwargs))
        return self.responses.pop(0)

    def put(self, url: str, **kwargs) -> FakeResponse:
        self.calls.append(("PUT", url, kwargs))
        return self.responses.pop(0)


@pytest.fixture
def fake_response_cls():
    return FakeResponse


@pytest.fixture
def fake_session_cls():
    return FakeSession
