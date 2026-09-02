"""eda_kba.py — exploratory analysis of the parsed KBA staging data.

Reads data/staging/kba_registrations.parquet (output of parse_kba.py),
prints a quick summary, and saves diagnostic charts to docs/eda/.

Purely diagnostic — nothing here feeds back into the pipeline.

Run:  python ingestion/eda_kba.py [--staging-dir ingestion/data/staging] [--out docs/eda]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: save PNGs, never open a window
import matplotlib.pyplot as plt
import pandas as pd

PLOT_STYLE = {
    "figure.figsize": (10, 6),
    "axes.grid": True,
    "grid.alpha": 0.3,
}


def load_staging(staging_dir: Path) -> pd.DataFrame:
    parquet = staging_dir / "kba_registrations.parquet"
    if not parquet.exists():
        raise FileNotFoundError(f"Run parse_kba.py first — missing {parquet}")
    return pd.read_parquet(parquet)


def summarize(df: pd.DataFrame) -> None:
    print(f"Shape: {df.shape[0]} rows x {df.shape[1]} cols")
    print(f"Months: {df['date'].nunique()}  "
          f"({df['date'].min().date()} -> {df['date'].max().date()})")
    print(f"Brands: {df['brand'].nunique()}")
    print("\nMissing values:")
    print(df.isnull().sum().to_string())
    print("\nTop 10 brands by total registrations:")
    print(df.groupby("brand")["registrations"].sum()
            .sort_values(ascending=False).head(10).to_string())


def chart_registrations_hist(df: pd.DataFrame, out: Path) -> None:
    plt.figure()
    df["registrations"].plot(kind="hist", bins=30, edgecolor="white", color="#4C72B0")
    plt.title("Distribution of monthly registrations per brand")
    plt.xlabel("Registrations")
    plt.ylabel("Frequency")
    plt.tight_layout()
    plt.savefig(out / "eda_hist_registrations.png", dpi=120)
    plt.close()


def chart_top_brands(df: pd.DataFrame, out: Path) -> None:
    top = df.groupby("brand")["registrations"].sum().sort_values(ascending=False).head(10)
    plt.figure()
    top.plot(kind="barh", color="#DD8452")
    plt.title("Top 10 brands — total registrations")
    plt.xlabel("Registrations")
    plt.gca().invert_yaxis()
    plt.tight_layout()
    plt.savefig(out / "eda_top_brands.png", dpi=120)
    plt.close()


def chart_top_bev(df: pd.DataFrame, out: Path) -> None:
    top = df.groupby("brand")["bev"].sum().sort_values(ascending=False).head(10)
    plt.figure()
    top.plot(kind="barh", color="#55A868")
    plt.title("Top 10 brands — battery-electric (BEV) registrations")
    plt.xlabel("BEV registrations")
    plt.gca().invert_yaxis()
    plt.tight_layout()
    plt.savefig(out / "eda_top_bev.png", dpi=120)
    plt.close()


def chart_ev_share_trend(df: pd.DataFrame, out: Path) -> None:
    """EV (BEV+PHEV) share per month for the big German brands."""
    brands = ["MERCEDES", "BMW", "AUDI", "VW"]
    sub = df[df["brand"].isin(brands)].copy()
    sub["ev_share"] = (sub["bev"] + sub["phev"]) / sub["registrations"] * 100
    pivot = sub.pivot_table(index="date", columns="brand", values="ev_share")
    plt.figure()
    pivot.plot(marker="o")
    plt.title("EV (BEV+PHEV) share of registrations by month")
    plt.ylabel("EV share %")
    plt.xlabel("Month")
    plt.tight_layout()
    plt.savefig(out / "eda_ev_share_trend.png", dpi=120)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="EDA on parsed KBA staging data")
    parser.add_argument("--staging-dir", type=Path, default=Path("ingestion/data/staging"))
    parser.add_argument("--out", type=Path, default=Path("docs/eda"))
    args = parser.parse_args()

    plt.rcParams.update(PLOT_STYLE)
    df = load_staging(args.staging_dir)
    summarize(df)

    args.out.mkdir(parents=True, exist_ok=True)
    chart_registrations_hist(df, args.out)
    chart_top_brands(df, args.out)
    chart_top_bev(df, args.out)
    chart_ev_share_trend(df, args.out)
    print(f"\nCharts written to {args.out.resolve()}")


if __name__ == "__main__":
    main()
