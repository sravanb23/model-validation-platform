"""
Download helper (task 7.0): manifest, path guard, gitignore.

No network: HTTP is replaced by a fake session. Downloaded bytes here are
SYNTHETIC placeholders.
"""

import hashlib
import json
import shutil
import subprocess

import pytest

from model_validation_platform.market_data.downloads import (
    CACHE_DIR,
    PROJECT_ROOT,
    RAW_DIR,
    USER_AGENT,
    RawDataStore,
)


class FakeResponse:
    def __init__(self, content, status=200):
        self.content = content
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")


class FakeSession:
    def __init__(self, content=b"synthetic,bytes\n", status=200):
        self.content = content
        self.status = status
        self.calls = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "timeout": timeout})
        return FakeResponse(self.content, self.status)


def _download(store, session, **overrides):
    kwargs = dict(
        source="example",
        url="https://example.org/file.zip",
        filename="file.zip",
        terms_version="example terms, checked 2026-12-22",
        session=session,
    )
    kwargs.update(overrides)
    return store.download(**kwargs)


def test_download_writes_file_and_manifest(tmp_path):
    session = FakeSession(b"SYNTHETIC payload")
    store = RawDataStore(tmp_path)

    record = _download(store, session)

    path = tmp_path / "example" / "file.zip"
    assert path.read_bytes() == b"SYNTHETIC payload"
    assert record.path == str(path.resolve())
    assert record.size_bytes == len(b"SYNTHETIC payload")
    assert record.sha256 == hashlib.sha256(b"SYNTHETIC payload").hexdigest()
    assert record.retrieved_at_utc.utcoffset().total_seconds() == 0

    manifest = json.loads(
        (tmp_path / "example" / "file.zip.manifest.json").read_text("utf-8")
    )
    assert manifest["url"] == "https://example.org/file.zip"
    assert manifest["sha256"] == record.sha256
    assert manifest["terms_version"] == "example terms, checked 2026-12-22"
    assert manifest["source"] == "example"

    assert session.calls[0]["headers"] == {"User-Agent": USER_AGENT}


def test_read_manifest_verifies_the_hash(tmp_path):
    store = RawDataStore(tmp_path)
    _download(store, FakeSession(b"SYNTHETIC original"))

    assert store.read_manifest("example", "file.zip").sha256 == hashlib.sha256(
        b"SYNTHETIC original"
    ).hexdigest()

    (tmp_path / "example" / "file.zip").write_bytes(b"SYNTHETIC tampered")

    with pytest.raises(ValueError, match="does not match its manifest"):
        store.read_manifest("example", "file.zip")


def test_read_manifest_requires_a_download(tmp_path):
    with pytest.raises(FileNotFoundError, match="download it first"):
        RawDataStore(tmp_path).read_manifest("example", "file.zip")


def test_http_errors_and_empty_responses(tmp_path):
    store = RawDataStore(tmp_path)

    with pytest.raises(RuntimeError, match="HTTP 404"):
        _download(store, FakeSession(status=404))

    with pytest.raises(ValueError, match="Empty response"):
        _download(store, FakeSession(content=b""))

    assert not (tmp_path / "example" / "file.zip").exists()


def test_terms_version_is_required(tmp_path):
    with pytest.raises(ValueError, match="terms version"):
        _download(RawDataStore(tmp_path), FakeSession(), terms_version="  ")


@pytest.mark.parametrize(
    "source, filename, message",
    [
        ("Bad-Source", "file.zip", "Invalid source"),
        ("example", "../escape.zip", "Invalid file name"),
        ("example", "sub/file.zip", "Invalid file name"),
        ("example", "..", "Invalid file name"),
    ],
)
def test_path_guard_rejects_bad_names(tmp_path, source, filename, message):
    with pytest.raises(ValueError, match=message):
        RawDataStore(tmp_path).path_for(source, filename)


def test_store_refuses_tracked_folders_inside_the_repository():
    for bad in (PROJECT_ROOT, PROJECT_ROOT / "src", PROJECT_ROOT / "data"):
        with pytest.raises(ValueError, match="only data/raw and data/cache"):
            RawDataStore(bad)


def test_store_accepts_the_gitignored_folders():
    assert RawDataStore(RAW_DIR).root == RAW_DIR.resolve()
    assert RawDataStore(CACHE_DIR).root == CACHE_DIR.resolve()
    assert RawDataStore().root == RAW_DIR.resolve()


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_raw_and_cache_folders_are_gitignored():
    for relative in ("data/raw/ken_french/x.zip", "data/cache/ken_french/x.csv"):
        completed = subprocess.run(
            ["git", "check-ignore", "-q", relative],
            cwd=PROJECT_ROOT,
        )
        assert completed.returncode == 0, f"{relative} is not gitignored"
