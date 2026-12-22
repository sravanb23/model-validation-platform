"""
Download third-party data files into the gitignored data folders (task 7.0).

Data rules (CLAUDE.md, DATA.md):

- Downloaded third-party data is never committed. Files go under
  ``data/raw/<source>/`` (as downloaded); parsed or derived local files go
  under ``data/cache/<source>/``. Both folders are gitignored.
- Every download writes a manifest next to the file: source, URL, UTC
  retrieval time, size, SHA-256 and the terms version recorded in DATA.md,
  so a result can be traced to its exact input.

``RawDataStore`` refuses to write anywhere else inside the repository. A
root outside the repository (for example a pytest ``tmp_path``) is allowed.
"""

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests
from pydantic import BaseModel


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CACHE_DIR = DATA_DIR / "cache"

ALLOWED_IN_REPO = (RAW_DIR, CACHE_DIR)

USER_AGENT = "model-validation-platform data loader"

_SOURCE_PATTERN = re.compile(r"^[a-z0-9_]+$")
_FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


class DownloadRecord(BaseModel):
    """Manifest of one downloaded file."""

    source: str
    url: str
    filename: str
    path: str
    retrieved_at_utc: datetime
    size_bytes: int
    sha256: str
    terms_version: str


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class RawDataStore:
    """A folder for downloaded files, guarded against writing into git."""

    def __init__(self, root: Path | str = RAW_DIR):
        root = Path(root).resolve()

        if _is_within(root, PROJECT_ROOT.resolve()) and not any(
            _is_within(root, allowed.resolve()) for allowed in ALLOWED_IN_REPO
        ):
            raise ValueError(
                f"Refusing to store downloaded data at {root}: inside the "
                "repository only data/raw and data/cache are allowed "
                "(they are gitignored)."
            )

        self.root = root

    def path_for(self, source: str, filename: str) -> Path:
        if not _SOURCE_PATTERN.match(source):
            raise ValueError(
                f"Invalid source name '{source}': use lowercase letters, "
                "digits and underscores."
            )

        if not _FILENAME_PATTERN.match(filename) or filename in {".", ".."}:
            raise ValueError(
                f"Invalid file name '{filename}': no path separators."
            )

        path = (self.root / source / filename).resolve()

        if not _is_within(path, self.root):
            raise ValueError(f"Refusing to write outside {self.root}.")

        return path

    @staticmethod
    def manifest_path(path: Path) -> Path:
        return path.with_name(path.name + ".manifest.json")

    def download(
        self,
        *,
        source: str,
        url: str,
        filename: str,
        terms_version: str,
        timeout: int = 60,
        session: requests.Session | None = None,
    ) -> DownloadRecord:
        """Fetch ``url`` into ``<root>/<source>/<filename>`` with a manifest."""

        if not terms_version.strip():
            raise ValueError(
                "A terms version (from DATA.md) is required for every download."
            )

        path = self.path_for(source, filename)

        getter = session.get if session is not None else requests.get
        response = getter(
            url, headers={"User-Agent": USER_AGENT}, timeout=timeout
        )
        response.raise_for_status()

        content = response.content

        if not content:
            raise ValueError(f"Empty response from {url}.")

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

        record = DownloadRecord(
            source=source,
            url=url,
            filename=filename,
            path=str(path),
            retrieved_at_utc=datetime.now(timezone.utc),
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            terms_version=terms_version,
        )

        self.manifest_path(path).write_text(
            record.model_dump_json(indent=2), encoding="utf-8"
        )

        return record

    def read_manifest(self, source: str, filename: str) -> DownloadRecord:
        """Load a manifest and check the file still matches its SHA-256."""

        path = self.path_for(source, filename)
        manifest = self.manifest_path(path)

        if not path.exists() or not manifest.exists():
            raise FileNotFoundError(
                f"{path} or its manifest is missing: download it first."
            )

        record = DownloadRecord.model_validate(
            json.loads(manifest.read_text(encoding="utf-8"))
        )

        actual = sha256_of(path)

        if actual != record.sha256:
            raise ValueError(
                f"{path} does not match its manifest (SHA-256 {actual} vs "
                f"{record.sha256}): re-download it."
            )

        return record
