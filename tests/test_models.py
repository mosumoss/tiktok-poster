from pathlib import Path

import pytest

from tiktok_poster.errors import ValidationError
from tiktok_poster.models import MAX_TITLE_LENGTH, Privacy, VideoPost


def test_valid_post(video_file: Path):
    post = VideoPost(video_path=video_file, title="hello #test")
    assert post.privacy is Privacy.PRIVATE
    assert post.video_size == 1024


def test_missing_file(tmp_path: Path):
    with pytest.raises(ValidationError, match="not found"):
        VideoPost(video_path=tmp_path / "nope.mp4", title="t")


def test_wrong_extension(tmp_path: Path):
    path = tmp_path / "clip.avi"
    path.write_bytes(b"x")
    with pytest.raises(ValidationError, match="unsupported"):
        VideoPost(video_path=path, title="t")


def test_empty_file(tmp_path: Path):
    path = tmp_path / "empty.mp4"
    path.write_bytes(b"")
    with pytest.raises(ValidationError, match="empty"):
        VideoPost(video_path=path, title="t")


def test_empty_title(video_file: Path):
    with pytest.raises(ValidationError, match="title"):
        VideoPost(video_path=video_file, title="   ")


def test_title_too_long(video_file: Path):
    with pytest.raises(ValidationError, match="exceeds"):
        VideoPost(video_path=video_file, title="a" * (MAX_TITLE_LENGTH + 1))


def test_privacy_from_label():
    assert Privacy.from_label("Public") is Privacy.PUBLIC
    assert Privacy.from_label("friends") is Privacy.FRIENDS
    assert Privacy.from_label(" private ") is Privacy.PRIVATE
    with pytest.raises(ValidationError):
        Privacy.from_label("secret")


def test_post_is_immutable(video_file: Path):
    post = VideoPost(video_path=video_file, title="t")
    with pytest.raises(AttributeError):
        post.title = "changed"
