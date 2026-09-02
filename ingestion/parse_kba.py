"""parse_kba.py — raw KBA FZ28 XLSX -> tidy staging DataFrame.

Raw -> tidy pandas DataFrame with columns:
    date, brand, registrations, alt_antrieb, alt_anteil_pct,
    bev, bev_anteil_pct, fuel_cell, phev, hybrid_total,
    hybrid_full, gas_total, hydrogen

Saves to data/staging/ as parquet (primary) + CSV (human-readable).

Handles BOTH the 2025 layout (60 brands, rows 13-72) and the 2026 layout
(70 brands, rows 13-81) — row counts are discovered dynamically, never
hardcoded, so the script keeps working as KBA adds brands.

Run:  python ingestion/parse_kba.py [--raw-dir data/raw] [--out data/staging]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd

# Column positions (1-based) in sheet "FZ 28.4", shared by 2025 + 2026.
# B=brand, C=total, D=alt.antrieb, E=alt.anteil, F=BEV, G=BEV.anteil,
# I=fuelcell, J=PHEV, K=hybrid gesamt, L=Voll-Hybrid, Q=Gas, R=Wasserstoff
COL = {
    "brand": 2,
    "registrations": 3,
    "alt_antrieb": 4,
    "alt_anteil_pct": 5,
    "bev": 6,
    "bev_anteil_pct": 7,
    "fuel_cell": 9,
    "phev": 10,
    "hybrid_total": 11,
    "hybrid_full": 12,
    "gas_total": 17,
    "hydrogen": 18,
}

# Brand rows we always drop (KBA summary / metadata rows).
SKIP_BRANDS = {"INSGESAMT", "SONSTIGE", None, ""}


def _month_year_from_filename(path: Path) -> str:
    """fz28_2026_03.xlsx -> '2026-03-01' (ISO date).

    Filename is the reliable source of truth. The worksheet title cell
    (B6) contains German month names that get mangled by encoding, so we
    don't parse it.
    """
    m = re.search(r"fz28_(\d{4})_(\d{2})\.xlsx", path.name)
    if not m:
        raise ValueError(f"filename does not match fz28_YYYY_MM.xlsx: {path.name}")
    return f"{m.group(1)}-{m.group(2)}-01"


def _is_brand_row(val) -> bool:
    """True when the cell looks like a real brand name (not a header/summary)."""
    if val is None:
        return False
    s = str(val).strip()
    if not s or s in SKIP_BRANDS:
        return False
    if s.startswith("zur") or s.startswith("FZ ") or s == "Marke":
        return False
    return True


def parse_fz28(path: Path) -> pd.DataFrame:
    """Parse one FZ28 XLSX file into a tidy DataFrame."""
    wb = openpyxl.load_workbook(path, data_only=True)
    if "FZ 28.4" not in wb.sheetnames:
        raise ValueError(f"{path.name}: no 'FZ 28.4' sheet (found {wb.sheetnames})")
    ws = wb["FZ 28.4"]

    date = _month_year_from_filename(path)

    records: list[dict] = []
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row, values_only=True):
        brand = row[COL["brand"] - 1] if len(row) >= COL["brand"] else None
        if not _is_brand_row(brand):
            continue

        def num(idx: int):
            v = row[idx - 1] if len(row) >= idx else None
            return 0 if v in (None, "-") else v

        records.append({
            "date": date,
            "brand": str(brand).strip(),
            "registrations": num(COL["registrations"]),
            "alt_antrieb": num(COL["alt_antrieb"]),
            "alt_anteil_pct": num(COL["alt_anteil_pct"]),
            "bev": num(COL["bev"]),
            "bev_anteil_pct": num(COL["bev_anteil_pct"]),
            "fuel_cell": num(COL["fuel_cell"]),
            "phev": num(COL["phev"]),
            "hybrid_total": num(COL["hybrid_total"]),
            "hybrid_full": num(COL["hybrid_full"]),
            "gas_total": num(COL["gas_total"]),
            "hydrogen": num(COL["hydrogen"]),
        })

    if not records:
        raise ValueError(f"{path.name}: no brand rows parsed")

    df = pd.DataFrame.from_records(records)
    df["date"] = pd.to_datetime(df["date"])
    for c in df.columns:
        if c not in ("date", "brand"):
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse KBA FZ28 XLSX -> tidy staging")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("data/staging"))
    args = parser.parse_args()

    files = sorted(args.raw_dir.glob("fz28_*.xlsx"))
    if not files:
        print(f"No fz28_*.xlsx files in {args.raw_dir}", file=sys.stderr)
        sys.exit(1)

    frames = [parse_fz28(f) for f in files]
    df = pd.concat(frames, ignore_index=True).sort_values(["date", "brand"])

    args.out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(args.out / "kba_registrations.parquet", index=False)
    df.to_csv(args.out / "kba_registrations.csv", index=False)

    print(f"Parsed {len(files)} file(s) -> {len(df)} rows")
    for f, fr in zip(files, frames):
        print(f"  {f.name}: {len(fr)} brand rows, "
              f"total={fr['registrations'].sum():,}")
    print(f"Wrote {args.out / 'kba_registrations.parquet'}")
    print(f"Wrote {args.out / 'kba_registrations.csv'}")


if __name__ == "__main__":
    main()
