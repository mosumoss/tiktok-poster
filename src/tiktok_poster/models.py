"""投稿データモデル。すべてimmutable（frozen dataclass）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from .errors import ValidationError

MAX_TITLE_LENGTH = 2200
MAX_VIDEO_BYTES = 1 * 1024**3  # 公式APIの上限 1GB（変わったらここを直す）
ALLOWED_SUFFIXES = (".mp4", ".mov", ".webm")


class Privacy(str, Enum):
    """公式APIの privacy_level 値。audit未通過アプリはPRIVATE強制になる。"""

    PUBLIC = "PUBLIC_TO_EVERYONE"
    FRIENDS = "MUTUAL_FOLLOW_FRIENDS"
    PRIVATE = "SELF_ONLY"

    @classmethod
    def from_label(cls, label: str) -> "Privacy":
        table = {"public": cls.PUBLIC, "friends": cls.FRIENDS, "private": cls.PRIVATE}
        key = label.strip().lower()
        if key not in table:
            raise ValidationError(f"unknown privacy label: {label!r} (use public/friends/private)")
        return table[key]


@dataclass(frozen=True)
class VideoPost:
    """1回の投稿リクエスト。生成時に検証する（fail fast）。"""

    video_path: Path
    title: str
    privacy: Privacy = Privacy.PRIVATE
    disable_comment: bool = False
    disable_duet: bool = False
    disable_stitch: bool = False

    def __post_init__(self) -> None:
        path = Path(self.video_path)
        object.__setattr__(self, "video_path", path)
        if not path.is_file():
            raise ValidationError(f"video file not found: {path}")
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            raise ValidationError(f"unsupported video format: {path.suffix}")
        size = path.stat().st_size
        if size == 0:
            raise ValidationError(f"video file is empty: {path}")
        if size > MAX_VIDEO_BYTES:
            raise ValidationError(f"video exceeds {MAX_VIDEO_BYTES} bytes: {size}")
        if not self.title.strip():
            raise ValidationError("title must not be empty")
        if len(self.title) > MAX_TITLE_LENGTH:
            raise ValidationError(f"title exceeds {MAX_TITLE_LENGTH} chars: {len(self.title)}")

    @property
    def video_size(self) -> int:
        return self.video_path.stat().st_size


@dataclass(frozen=True)
class PostResult:
    """投稿結果。adapterフィールドでどの経路で投稿されたか分かる。"""

    adapter: str
    status: str  # "PUBLISH_COMPLETE" / "SENT_TO_INBOX" / "UPLOADED" など
    publish_id: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)
