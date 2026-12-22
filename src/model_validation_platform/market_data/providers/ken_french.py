"""
Ken French Data Library loader (task 7.1).

Terms (DATA.md, re-checked 2026-12-22): use "as academics would, to produce
summary statistics, charts, and figures"; **no redistribution in any form**,
and the permission "may be rescinded". So:

- files are downloaded only into ``data/raw/ken_french/`` (gitignored),
  through ``RawDataStore``, with a manifest;
- tests use synthetic files built in the same layout, never real data;
- publishing results needs the owner's approval, logged in DATA.md.

File layout (daily CSV inside a ZIP): a few lines of notes, then one or more
sections. Each section is a title line (e.g. "  Average Value Weighted
Returns -- Daily"), a header line starting with a comma, and rows
``YYYYMMDD, r1, r2, ...`` in **percent**, ending at a blank line. Missing
data are -99.99 or -999.

Returns are converted from percent to **decimals** here, at the boundary.
"""

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from model_validation_platform.market_data.downloads import (
    DownloadRecord,
    RawDataStore,
)


SOURCE = "ken_french"

BASE_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"

INDUSTRY_10_DAILY = "10_Industry_Portfolios_daily_CSV.zip"

VALUE_WEIGHTED_DAILY = "Average Value Weighted Returns -- Daily"
EQUAL_WEIGHTED_DAILY = "Average Equal Weighted Returns -- Daily"

TERMS_VERSION = (
    "Ken French Data Library page, checked 2026-12-22: academic use for "
    "summary statistics, charts and figures; no redistribution; permission "
    "may be rescinded"
)

ATTRIBUTION = "Source: Kenneth R. French Data Library (Fama/French)."

MISSING_CODES = (-99.99, -999.0)


def download(
    filename: str = INDUSTRY_10_DAILY,
    store: RawDataStore | None = None,
    **kwargs,
) -> DownloadRecord:
    """Download one library file into ``data/raw/ken_french/``."""

    store = store or RawDataStore()

    return store.download(
        source=SOURCE,
        url=BASE_URL + filename,
        filename=filename,
        terms_version=TERMS_VERSION,
        **kwargs,
    )


def read_zip_text(path: Path | str) -> str:
    """Return the text of the single CSV inside a library ZIP file."""

    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]

        if len(names) != 1:
            raise ValueError(
                f"Expected one file in {path}, found {len(names)}: {names}."
            )

        return archive.read(names[0]).decode("latin-1")


def parse_section(text: str, section: str, source_label: str) -> pd.DataFrame:
    """
    Parse one section of a daily library CSV into a DataFrame of decimal
    returns with a DatetimeIndex. Missing codes become NaN.
    """

    lines = text.splitlines()

    titles = [i for i, line in enumerate(lines) if line.strip() == section]

    if not titles:
        raise ValueError(f"Section '{section}' not found.")

    if len(titles) > 1:
        raise ValueError(f"Section '{section}' appears more than once.")

    header_index = titles[0] + 1

    if header_index >= len(lines) or not lines[header_index].startswith(","):
        raise ValueError(
            f"Section '{section}' has no column header line after its title."
        )

    columns = [name.strip() for name in lines[header_index].split(",")[1:]]

    if not columns or any(not name for name in columns):
        raise ValueError(f"Section '{section}' has empty column names.")

    dates = []
    rows = []

    for number, line in enumerate(lines[header_index + 1:], header_index + 2):
        if not line.strip():
            break

        fields = [field.strip() for field in line.split(",")]

        if len(fields) != len(columns) + 1:
            raise ValueError(
                f"Line {number}: expected {len(columns) + 1} fields, "
                f"got {len(fields)}."
            )

        try:
            dates.append(pd.to_datetime(fields[0], format="%Y%m%d"))
            rows.append([float(field) for field in fields[1:]])
        except ValueError as error:
            raise ValueError(f"Line {number}: {error}") from error

    if not rows:
        raise ValueError(f"Section '{section}' has no data rows.")

    values = np.array(rows, dtype=float)

    for code in MISSING_CODES:
        values[np.isclose(values, code)] = np.nan

    frame = pd.DataFrame(
        values / 100.0,  # percent -> decimal
        index=pd.DatetimeIndex(dates, name="date"),
        columns=columns,
    )

    if not frame.index.is_unique:
        raise ValueError(f"Section '{section}' has duplicate dates.")

    if not frame.index.is_monotonic_increasing:
        raise ValueError(f"Section '{section}' dates are not ascending.")

    frame.attrs["synthetic"] = False
    frame.attrs["source"] = f"{source_label} ({section}); {ATTRIBUTION}"

    return frame


def load_industry_daily(
    *,
    store: RawDataStore | None = None,
    filename: str = INDUSTRY_10_DAILY,
    section: str = VALUE_WEIGHTED_DAILY,
) -> tuple[pd.DataFrame, DownloadRecord]:
    """
    Load a downloaded industry-portfolio file (verified against its
    manifest). Returns the decimal returns and the manifest record.
    """

    store = store or RawDataStore()

    record = store.read_manifest(SOURCE, filename)
    text = read_zip_text(record.path)

    frame = parse_section(text, section, source_label=filename)
    frame.attrs["sha256"] = record.sha256

    return frame, record
