"""
Ken French Data Library loader (task 7.1).

No real library data is used here (DATA.md: no redistribution). Every file
is SYNTHETIC: made-up numbers written in the library's daily CSV layout and
zipped inside the test.
"""

import zipfile

import numpy as np
import pandas as pd
import pytest

from model_validation_platform.market_data.downloads import RawDataStore
from model_validation_platform.market_data.providers import ken_french
from model_validation_platform.market_data.providers.ken_french import (
    EQUAL_WEIGHTED_DAILY,
    VALUE_WEIGHTED_DAILY,
    load_industry_daily,
    parse_section,
    read_zip_text,
)


SYNTHETIC_CSV = """This file is SYNTHETIC test data in the library's layout.
It contains made-up value- and equal-weighted returns.

Missing data are indicated by -99.99 or -999.


  Average Value Weighted Returns -- Daily
,NoDur,Durbl,HiTec
20080102,   1.25,  -0.50,   0.00
20080103,  -2.00, -99.99,   3.10
20080104,   0.10,   0.20, -999

  Average Equal Weighted Returns -- Daily
,NoDur,Durbl,HiTec
20080102,   9.00,   9.00,   9.00
20080103,   9.00,   9.00,   9.00
20080104,   9.00,   9.00,   9.00

Copyright SYNTHETIC
"""


def _zip(tmp_path, text=SYNTHETIC_CSV, name="synthetic.csv"):
    path = tmp_path / "synthetic.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(name, text)
    return path


def test_parses_value_weighted_section_in_decimals():
    frame = parse_section(SYNTHETIC_CSV, VALUE_WEIGHTED_DAILY, "synthetic.csv")

    assert list(frame.columns) == ["NoDur", "Durbl", "HiTec"]
    assert list(frame.index) == list(
        pd.to_datetime(["2008-01-02", "2008-01-03", "2008-01-04"])
    )
    # Percent -> decimal: 1.25% = 0.0125.
    assert frame.loc["2008-01-02", "NoDur"] == pytest.approx(0.0125, abs=1e-15)
    assert frame.loc["2008-01-03", "NoDur"] == pytest.approx(-0.02, abs=1e-15)
    assert frame.loc["2008-01-03", "HiTec"] == pytest.approx(0.031, abs=1e-15)
    assert frame.attrs["synthetic"] is False
    assert "Kenneth R. French" in frame.attrs["source"]


def test_missing_codes_become_nan():
    frame = parse_section(SYNTHETIC_CSV, VALUE_WEIGHTED_DAILY, "synthetic.csv")

    assert np.isnan(frame.loc["2008-01-03", "Durbl"])  # -99.99
    assert np.isnan(frame.loc["2008-01-04", "HiTec"])  # -999
    assert frame.isna().sum().sum() == 2


def test_sections_are_kept_apart():
    equal = parse_section(SYNTHETIC_CSV, EQUAL_WEIGHTED_DAILY, "synthetic.csv")

    assert len(equal) == 3
    assert (equal == 0.09).all().all()


@pytest.mark.parametrize(
    "text, message",
    [
        (SYNTHETIC_CSV.replace("Average Value", "Avg Value"), "not found"),
        (
            SYNTHETIC_CSV.replace(",NoDur,Durbl,HiTec\n20080102,   1.25",
                                  "20080102,   1.25", 1),
            "no column header",
        ),
        (SYNTHETIC_CSV.replace("20080103,  -2.00, -99.99,   3.10",
                               "20080103,  -2.00, -99.99"), "expected 4 fields"),
        (SYNTHETIC_CSV.replace("20080104,   0.10", "2008-01-04,   0.10"),
         "Line 11:"),
        (SYNTHETIC_CSV.replace("20080103,  -2.00", "20080102,  -2.00"),
         "duplicate dates"),
        (SYNTHETIC_CSV.replace("20080104,   0.10", "20080101,   0.10"),
         "not ascending"),
        (SYNTHETIC_CSV.replace("   1.25", "   abc"), "Line 9:"),
    ],
)
def test_malformed_files_fail_clearly(text, message):
    with pytest.raises(ValueError, match=message):
        parse_section(text, VALUE_WEIGHTED_DAILY, "synthetic.csv")


def test_section_without_rows_fails():
    text = "  Average Value Weighted Returns -- Daily\n,A,B\n\n"

    with pytest.raises(ValueError, match="no data rows"):
        parse_section(text, VALUE_WEIGHTED_DAILY, "synthetic.csv")


def test_duplicate_section_title_fails():
    text = SYNTHETIC_CSV.replace(EQUAL_WEIGHTED_DAILY, VALUE_WEIGHTED_DAILY)

    with pytest.raises(ValueError, match="more than once"):
        parse_section(text, VALUE_WEIGHTED_DAILY, "synthetic.csv")


def test_read_zip_text(tmp_path):
    assert read_zip_text(_zip(tmp_path)) == SYNTHETIC_CSV


def test_zip_with_several_files_fails(tmp_path):
    path = tmp_path / "two.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("a.csv", "x")
        archive.writestr("b.csv", "y")

    with pytest.raises(ValueError, match="Expected one file"):
        read_zip_text(path)


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, content):
        self.content = content
        self.urls = []

    def get(self, url, headers=None, timeout=None):
        self.urls.append(url)
        return FakeResponse(self.content)


def test_download_and_load_round_trip(tmp_path):
    zipped = _zip(tmp_path).read_bytes()
    store = RawDataStore(tmp_path / "raw")
    session = FakeSession(zipped)

    record = ken_french.download(store=store, session=session)

    assert session.urls == [ken_french.BASE_URL + ken_french.INDUSTRY_10_DAILY]
    assert record.source == "ken_french"
    assert "no redistribution" in record.terms_version

    frame, loaded = load_industry_daily(store=store)

    assert loaded.sha256 == record.sha256
    assert frame.attrs["sha256"] == record.sha256
    assert frame.shape == (3, 3)
    assert frame.loc["2008-01-02", "NoDur"] == pytest.approx(0.0125, abs=1e-15)


def test_load_requires_a_download(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_industry_daily(store=RawDataStore(tmp_path))
