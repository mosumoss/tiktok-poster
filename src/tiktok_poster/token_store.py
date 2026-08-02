"""アクセストークンの永続化。var/tokens.json に保存（.gitignore済み）。

公式のアクセストークンは24時間で失効するため、refresh後の最新トークンをここに保存する。
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

EXPIRY_MARGIN_SECONDS = 300  # 期限5分前には失効扱いにして先にrefreshする


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    refresh_token: str
    expires_at: float  # epoch秒

    def is_expired(self, now: float | None = None) -> bool:
        current = time.time() if now is None else now
        return current >= self.expires_at - EXPIRY_MARGIN_SECONDS


def save_tokens(path: Path, tokens: TokenSet) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "access_token": tokens.access_token,
        "refresh_token": tokens.refresh_token,
        "expires_at": tokens.expires_at,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_tokens(path: Path) -> TokenSet | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return TokenSet(
            access_token=str(data["access_token"]),
            refresh_token=str(data["refresh_token"]),
            expires_at=float(data["expires_at"]),
        )
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None  # 壊れたファイルは「なし」扱い（次のrefreshで作り直す）
