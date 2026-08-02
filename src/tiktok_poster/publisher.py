"""Publisherインターフェースとフォールバックチェーン。

新アダプタの追加手順:
  1. adapters/ に post()/available()/name を持つクラスを作る
  2. config.KNOWN_ADAPTERS に名前を足す
  3. cli.build_publisher() の生成分岐に足す
これだけ。他のファイルは触らない。
"""
from __future__ import annotations

from typing import Protocol, Sequence, runtime_checkable

from .errors import AllAdaptersFailedError, TikTokPosterError
from .models import PostResult, VideoPost


@runtime_checkable
class Publisher(Protocol):
    """全アダプタが実装する共通インターフェース。"""

    name: str

    def available(self) -> tuple[bool, str]:
        """(利用可能か, 理由) を返す。理由は不可時の診断メッセージ。"""
        ...

    def post(self, post: VideoPost) -> PostResult:
        ...


class FallbackPublisher:
    """アダプタを順に試し、失敗したら次へ。全滅なら全失敗理由付きで例外。"""

    name = "fallback"

    def __init__(self, adapters: Sequence[Publisher]) -> None:
        if not adapters:
            raise ValueError("at least one adapter is required")
        self._adapters = tuple(adapters)

    @property
    def adapters(self) -> tuple[Publisher, ...]:
        return self._adapters

    def available(self) -> tuple[bool, str]:
        reasons = []
        for adapter in self._adapters:
            ok, reason = adapter.available()
            if ok:
                return True, f"{adapter.name} is available"
            reasons.append(f"{adapter.name}: {reason}")
        return False, "; ".join(reasons)

    def post(self, post: VideoPost) -> PostResult:
        failures: dict[str, str] = {}
        for adapter in self._adapters:
            ok, reason = adapter.available()
            if not ok:
                failures[adapter.name] = f"unavailable: {reason}"
                continue
            try:
                return adapter.post(post)
            except TikTokPosterError as exc:
                failures[adapter.name] = str(exc)
        raise AllAdaptersFailedError(failures)
