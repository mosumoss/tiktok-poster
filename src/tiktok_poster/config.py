"""環境変数ベースの設定。シークレットは .env にユーザーが手動記入する（nanoで編集）。

環境変数一覧は .env.example を正とする。ここに新しい設定を足したら .env.example も更新すること。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .errors import ConfigError

DEFAULT_API_BASE = "https://open.tiktokapis.com"
KNOWN_ADAPTERS = ("official", "browser")


def load_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE 形式の .env を読む。既存の os.environ は上書きしない。"""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    for key, value in values.items():
        os.environ.setdefault(key, value)
    return values


@dataclass(frozen=True)
class Config:
    adapter_order: tuple[str, ...]
    client_key: str | None
    client_secret: str | None
    refresh_token: str | None
    token_file: Path
    cookies_file: Path | None
    api_base: str = DEFAULT_API_BASE

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Config":
        env = env if env is not None else os.environ
        order = tuple(
            name.strip()
            for name in env.get("TIKTOK_ADAPTERS", "official,browser").split(",")
            if name.strip()
        )
        if not order:
            raise ConfigError("TIKTOK_ADAPTERS is empty")
        unknown = [name for name in order if name not in KNOWN_ADAPTERS]
        if unknown:
            raise ConfigError(f"unknown adapter(s): {unknown} (known: {KNOWN_ADAPTERS})")
        cookies = env.get("TIKTOK_COOKIES_FILE", "").strip()
        return cls(
            adapter_order=order,
            client_key=env.get("TIKTOK_CLIENT_KEY") or None,
            client_secret=env.get("TIKTOK_CLIENT_SECRET") or None,
            refresh_token=env.get("TIKTOK_REFRESH_TOKEN") or None,
            token_file=Path(env.get("TIKTOK_TOKEN_FILE", "var/tokens.json")),
            cookies_file=Path(cookies) if cookies else None,
            api_base=env.get("TIKTOK_API_BASE", DEFAULT_API_BASE).rstrip("/"),
        )
