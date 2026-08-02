import os
from pathlib import Path

import pytest

from tiktok_poster.config import DEFAULT_API_BASE, Config, load_env_file
from tiktok_poster.errors import ConfigError


def test_defaults_from_empty_env():
    config = Config.from_env(env={})
    assert config.adapter_order == ("official", "browser")
    assert config.client_key is None
    assert config.api_base == DEFAULT_API_BASE
    assert config.cookies_file is None


def test_full_env():
    config = Config.from_env(
        env={
            "TIKTOK_ADAPTERS": "browser",
            "TIKTOK_CLIENT_KEY": "k",
            "TIKTOK_CLIENT_SECRET": "s",
            "TIKTOK_REFRESH_TOKEN": "r",
            "TIKTOK_TOKEN_FILE": "/tmp/t.json",
            "TIKTOK_COOKIES_FILE": "/tmp/c.txt",
            "TIKTOK_API_BASE": "https://api.example.com/",
        }
    )
    assert config.adapter_order == ("browser",)
    assert config.api_base == "https://api.example.com"  # 末尾スラッシュ除去
    assert config.cookies_file == Path("/tmp/c.txt")


def test_unknown_adapter_rejected():
    with pytest.raises(ConfigError, match="unknown adapter"):
        Config.from_env(env={"TIKTOK_ADAPTERS": "official,magic"})


def test_empty_adapters_rejected():
    with pytest.raises(ConfigError, match="empty"):
        Config.from_env(env={"TIKTOK_ADAPTERS": " , "})


def test_load_env_file(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TT_TEST_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('# comment\nTT_TEST_KEY="abc"\nBROKEN LINE\n', encoding="utf-8")
    values = load_env_file(env_file)
    assert values == {"TT_TEST_KEY": "abc"}
    assert os.environ["TT_TEST_KEY"] == "abc"
    monkeypatch.delenv("TT_TEST_KEY")


def test_load_env_file_does_not_override(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TT_TEST_KEY2", "original")
    env_file = tmp_path / ".env"
    env_file.write_text("TT_TEST_KEY2=overridden\n", encoding="utf-8")
    load_env_file(env_file)
    assert os.environ["TT_TEST_KEY2"] == "original"


def test_load_env_file_missing(tmp_path: Path):
    assert load_env_file(tmp_path / "nope.env") == {}
