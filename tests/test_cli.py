import pytest

from tiktok_poster import cli
from tiktok_poster.config import Config
from tiktok_poster.models import PostResult
from tiktok_poster.publisher import FallbackPublisher


def test_build_publisher_respects_order(config):
    publisher = cli.build_publisher(config)
    assert [adapter.name for adapter in publisher.adapters] == ["official", "browser"]

    from dataclasses import replace

    reversed_config = replace(config, adapter_order=("browser", "official"))
    publisher = cli.build_publisher(reversed_config)
    assert [adapter.name for adapter in publisher.adapters] == ["browser", "official"]


def test_check_command_no_creds(tmp_path, capsys, monkeypatch):
    for key in (
        "TIKTOK_CLIENT_KEY",
        "TIKTOK_CLIENT_SECRET",
        "TIKTOK_REFRESH_TOKEN",
        "TIKTOK_COOKIES_FILE",
        "TIKTOK_ADAPTERS",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TIKTOK_TOKEN_FILE", str(tmp_path / "tokens.json"))
    exit_code = cli.main(["--env", str(tmp_path / "no.env"), "check"])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "❌ official" in out
    assert "❌ browser" in out


def test_post_command_uses_publisher(video_file, monkeypatch, capsys, tmp_path):
    class StubPublisher:
        def post(self, post):
            return PostResult(adapter="official", status="PUBLISH_COMPLETE", publish_id="p1")

    monkeypatch.setattr(cli, "build_publisher", lambda config: StubPublisher())
    monkeypatch.setenv("TIKTOK_TOKEN_FILE", str(tmp_path / "tokens.json"))
    exit_code = cli.main(
        ["--env", str(tmp_path / "no.env"), "post", str(video_file), "--title", "hello"]
    )
    out = capsys.readouterr().out
    assert exit_code == 0
    assert "posted via official" in out
    assert "p1" in out


def test_post_command_validation_error(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("TIKTOK_TOKEN_FILE", str(tmp_path / "tokens.json"))
    exit_code = cli.main(
        ["--env", str(tmp_path / "no.env"), "post", str(tmp_path / "nope.mp4"), "--title", "x"]
    )
    err = capsys.readouterr().err
    assert exit_code == 1
    assert "not found" in err
