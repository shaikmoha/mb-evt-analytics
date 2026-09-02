"""Tests for ingestion/parse_kba.py — the raw XLSX -> tidy DataFrame step.

These are the FIRST tests of the project (playbook Phase 1, step 4b).
They lock in the contract of the parser:

    raw FZ 28.4 XLSX  ->  tidy DataFrame with EXACTLY these 13 columns,
                          no nulls in key fields, non-negative counts,
                          and KBA summary rows (INSGESAMT / SONSTIGE) dropped.

We test against a small committed fixture (tests/fixtures/fz28_2026_01.xlsx)
rather than the real downloads, so the suite runs anywhere — including CI,
where the real raw files are never present (data/ is gitignored).
"""

from pathlib import Path

import pytest

from ingestion.parse_kba import parse_fz28

# The exact column contract the parser must produce, in order.
EXPECTED_COLUMNS = [
    "date",
    "brand",
    "registrations",
    "alt_antrieb",
    "alt_anteil_pct",
    "bev",
    "bev_anteil_pct",
    "fuel_cell",
    "phev",
    "hybrid_total",
    "hybrid_full",
    "gas_total",
    "hydrogen",
]

FIXTURE = Path(__file__).parent / "fixtures" / "fz28_2026_01.xlsx"


@pytest.fixture(scope="module")
def parsed():
    """Parse the fixture once per module — the parser is pure, so we
    don't pay the XLSX read cost for every test."""
    return parse_fz28(FIXTURE)


def test_output_has_exact_columns(parsed):
    """The schema is the parser's contract — any drift should fail loudly,
    not be silently tolerated by downstream models."""
    assert list(parsed.columns) == EXPECTED_COLUMNS


def test_no_nulls_in_key_fields(parsed):
    """date/brand/registrations are the grain of the table. A null here
    means a malformed row slipped through and would poison the warehouse."""
    for col in ["date", "brand", "registrations"]:
        assert parsed[col].isnull().sum() == 0, f"nulls found in {col}"


def test_registrations_non_negative(parsed):
    """A negative registration count is physically impossible — this is the
    seed of the later custom dbt quality test (Phase 6)."""
    assert (parsed["registrations"] >= 0).all()


def test_date_parsed_from_filename(parsed):
    """The month comes from the filename (fz28_2026_01.xlsx -> 2026-01-01),
    NOT from the worksheet title cell, which has encoding-mangled German
    month names. This asserts the source of truth stays the filename."""
    assert (parsed["date"] == "2026-01-01").all()


def test_total_rows_dropped(parsed):
    """KBA summary rows (INSGESAMT = grand total, SONSTIGE = 'other') are
    not brands. They must never reach staging, or they'd inflate every
    brand-level aggregation downstream."""
    brands = set(parsed["brand"])
    assert "INSGESAMT" not in brands
    assert "SONSTIGE" not in brands


def test_only_real_brands_parsed(parsed):
    """The fixture has 4 data rows: 2 real brands + 2 summary rows that
    must be dropped — so exactly 2 brands should survive."""
    assert len(parsed) == 2
    assert set(parsed["brand"]) == {"ALFA ROMEO", "ALPINE"}


def test_counts_are_integers(parsed):
    """Registration counts are whole numbers. The parser coerces '-' (the
    KBA 'no data' marker) to 0 and casts to int — assert that held."""
    for col in ["registrations", "bev", "phev", "hybrid_total"]:
        assert parsed[col].dtype.kind == "i", f"{col} is not integer"
