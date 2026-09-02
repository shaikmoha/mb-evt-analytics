"""fetch_kba.py — download raw KBA FZ28 monthly files into data/raw/.

ZERO transformation. Raw is immutable (same rule as the housing pipeline).

FZ28 = "Neuzulassungen von Personenkraftwagen nach Marken sowie nach
        ausgewählten Kraftstoffarten bzw. Energiequellen"
        (new passenger-car registrations by brand and fuel type).

Source page:
    https://www.kba.de/DE/Statistik/Fahrzeuge/Neuzulassungen/Umwelt/n_umwelt_node.html
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import requests

KBA_BASE = "https://www.kba.de"
FZ28_TEMPLATE = (
    "/SharedDocs/Downloads/DE/Statistik/Fahrzeuge/FZ28/"
    "fz28_{year}_{month:02d}.xlsx?__blob=publicationFile&v=2"
)


def fetch_year(year: int, raw_dir: Path, timeout: int = 120) -> list[Path]:
    """Download every FZ28 monthly file available for `year`."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    today = date.today()

    for month in range(1, 13):
        # Don't fetch months that haven't happened yet.
        if year > today.year or (year == today.year and month > today.month):
            break

        url = KBA_BASE + FZ28_TEMPLATE.format(year=year, month=month)
        fname = f"fz28_{year}_{month:02d}.xlsx"
        out = raw_dir / fname

        if out.exists() and out.stat().st_size > 1000:
            print(f"[skip] {fname} already downloaded")
            saved.append(out)
            continue

        print(f"[fetch] {url}")
        resp = requests.get(url, timeout=timeout, allow_redirects=True)
        if resp.status_code != 200:
            print(f"[warn] {fname} -> HTTP {resp.status_code} (not yet published?)")
            continue

        out.write_bytes(resp.content)
        print(f"[ok]   {fname} ({len(resp.content):,} bytes)")
        saved.append(out)

    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Download KBA FZ28 monthly files")
    parser.add_argument(
        "--year", type=int, default=date.today().year,
        help="Year to fetch (default: current year)",
    )
    parser.add_argument(
        "--raw-dir", type=Path, default=Path("data/raw"),
        help="Output directory (default: data/raw)",
    )
    args = parser.parse_args()

    saved = fetch_year(args.year, args.raw_dir)
    if not saved:
        print("No files downloaded.", file=sys.stderr)
        sys.exit(1)

    print(f"\nDone — {len(saved)} file(s) in {args.raw_dir.resolve()}")


if __name__ == "__main__":
    main()
