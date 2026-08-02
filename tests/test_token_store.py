from pathlib import Path

from tiktok_poster.token_store import TokenSet, load_tokens, save_tokens


def test_roundtrip(tmp_path: Path):
    path = tmp_path / "var" / "tokens.json"
    tokens = TokenSet(access_token="a", refresh_token="r", expires_at=2000000000.0)
    save_tokens(path, tokens)
    loaded = load_tokens(path)
    assert loaded == tokens


def test_load_missing(tmp_path: Path):
    assert load_tokens(tmp_path / "nope.json") is None


def test_load_corrupt(tmp_path: Path):
    path = tmp_path / "tokens.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_tokens(path) is None


def test_load_incomplete(tmp_path: Path):
    path = tmp_path / "tokens.json"
    path.write_text('{"access_token": "a"}', encoding="utf-8")
    assert load_tokens(path) is None


def test_expiry_margin():
    tokens = TokenSet(access_token="a", refresh_token="r", expires_at=1000.0)
    assert not tokens.is_expired(now=0.0)
    assert tokens.is_expired(now=800.0)  # 期限5分前から失効扱い
    assert tokens.is_expired(now=1001.0)
