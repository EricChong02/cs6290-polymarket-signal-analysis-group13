#!/usr/bin/env python3
"""
Render data_scraper/data/analysis_results.csv as an English figure (matplotlib table).

Usage:
    python scripts/draw_analysis_results_table_en.py
    python scripts/draw_analysis_results_table_en.py --csv data_scraper/data/analysis_results.csv --out docs/images/analysis_results_en.png

Requires: matplotlib, pandas
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def load_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {
        "liquidity_tier",
        "n_markets",
        "n_rows",
        "n_spikes",
        "n_pre_news_rows",
        "pre_news_rate",
        "z_stat",
        "p_value",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing columns: {missing}")
    return df


def draw_table(csv_path: Path, out_path: Path, dpi: int) -> None:
    df = load_csv(csv_path)

    rows = []
    for _, r in df.iterrows():
        tier = str(r["liquidity_tier"]).strip().lower()
        tier_en = "High" if tier == "high" else "Low" if tier == "low" else tier.title()
        rate = float(r["pre_news_rate"])
        rows.append(
            [
                tier_en,
                f"{int(r['n_markets']):,}",
                f"{int(r['n_rows']):,}",
                f"{int(r['n_spikes']):,}",
                f"{int(r['n_pre_news_rows']):,}",
                f"{rate * 100:.2f}%",
            ]
        )

    z_val = df["z_stat"].iloc[0]
    p_val = df["p_value"].iloc[0]
    try:
        z_str = f"{float(z_val):.4f}"
    except (TypeError, ValueError):
        z_str = str(z_val)
    try:
        p_str = f"{float(p_val):.4f}"
    except (TypeError, ValueError):
        p_str = str(p_val)

    headers = [
        "Liquidity tier",
        "Markets",
        "Hourly rows",
        "Spikes",
        "Pre-news rows",
        "Pre-news rate",
    ]

    fig, ax = plt.subplots(figsize=(12.5, 4.2), dpi=dpi)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    fig.suptitle(
        "Liquidity-stratified validation (run_analysis.py → analysis_results.csv)",
        fontsize=12,
        fontweight="bold",
        color="#1a1a1a",
        y=0.96,
    )
    subtitle = (
        "Metric: pre-news rate = (pre-news rows in tier) / (all hourly rows in tier). "
        "Spike: |Δyes_price| > 0.05; pre-news: up to 2 hours before each spike."
    )
    fig.text(0.5, 0.88, subtitle, ha="center", fontsize=8.5, color="#444444", wrap=True)

    tbl = ax.table(
        cellText=rows,
        colLabels=headers,
        loc="center",
        cellLoc="center",
        colLoc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9)
    tbl.scale(1.0, 2.2)
    for (row, col), cell in tbl.get_celld().items():
        if row == 0:
            cell.set_facecolor("#1E6BA8")
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("#f0f7fc" if row % 2 == 1 else "#ffffff")
        cell.set_edgecolor("#cccccc")

    stats_line = (
        f"Two-proportion Z-test (high vs low):  Z = {z_str}   |   two-sided p = {p_str}   "
        f"({'not significant at α = 0.05' if float(p_str) >= 0.05 else 'significant at α = 0.05'})"
    )
    fig.text(0.5, 0.12, stats_line, ha="center", fontsize=9, color="#222222")

    fig.text(
        0.5,
        0.04,
        f"Source: {csv_path.as_posix()}",
        ha="center",
        fontsize=7.5,
        color="#666666",
    )

    plt.subplots_adjust(top=0.82, bottom=0.18, left=0.06, right=0.94)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--csv",
        type=Path,
        default=root / "data_scraper" / "data" / "analysis_results.csv",
        help="Path to analysis_results.csv",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=root / "docs" / "images" / "analysis_results_en.png",
        help="Output PNG path",
    )
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args()
    draw_table(args.csv, args.out, args.dpi)


if __name__ == "__main__":
    main()
