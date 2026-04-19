#!/usr/bin/env python3
"""
Render README §2 five-layer pipeline as a vertical (top-to-bottom) arrow diagram (English).

Usage:
    python scripts/draw_pipeline_five_layers.py
    python scripts/draw_pipeline_five_layers.py --out docs/images/pipeline_five_layers.png

Requires: matplotlib
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches


def draw_pipeline(
    out_path: Path,
    *,
    figsize: tuple[float, float] = (8.5, 12.0),
    dpi: int = 150,
) -> None:
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
    plt.rcParams["axes.unicode_minus"] = False

    layers = [
        "Data collection",
        "Data standardization",
        "Anomaly detection",
        "Decision fusion",
        "Empirical analysis",
    ]
    subtitles = [
        "Gamma / CLOB / Data API",
        "polymarket_clean.csv",
        "ZScore / Volume / Threshold",
        "Conflict / Confidence / Fusion",
        "Stratified stats · significance tests",
    ]

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    n = len(layers)
    color_fill = "#E8F4FC"
    color_edge = "#1E6BA8"
    arrow_color = "#333333"

    margin_bottom = 0.08
    margin_top_title = 0.06
    title_block = 0.045
    gap_between = 0.022
    box_h = (1.0 - margin_bottom - margin_top_title - title_block - (n - 1) * gap_between) / n
    x0, box_w = 0.12, 0.76

    y_top = 1.0 - margin_top_title - title_block
    y_positions: list[tuple[float, float]] = []
    for i in range(n):
        y_bot = y_top - box_h
        y_positions.append((y_top, y_bot))
        y_top = y_bot - gap_between

    for i, (title, sub) in enumerate(zip(layers, subtitles)):
        y_top_i, y_bot_i = y_positions[i]
        rect = mpatches.FancyBboxPatch(
            (x0, y_bot_i),
            box_w,
            y_top_i - y_bot_i,
            boxstyle="round,pad=0.012,rounding_size=0.012",
            linewidth=1.6,
            edgecolor=color_edge,
            facecolor=color_fill,
        )
        ax.add_patch(rect)
        cx = x0 + box_w / 2
        mid_y = (y_top_i + y_bot_i) / 2
        ax.text(
            cx,
            mid_y + 0.018,
            title,
            ha="center",
            va="center",
            fontsize=12,
            fontweight="bold",
            color="#0D2C4A",
        )
        ax.text(
            cx,
            mid_y - 0.028,
            sub,
            ha="center",
            va="center",
            fontsize=8.5,
            color="#444444",
            linespacing=1.15,
        )

    for i in range(n - 1):
        _yt, y_bot_upper = y_positions[i]
        y_top_lower, _yb = y_positions[i + 1]
        ax.annotate(
            "",
            xy=(x0 + box_w / 2, y_top_lower),
            xytext=(x0 + box_w / 2, y_bot_upper),
            arrowprops=dict(
                arrowstyle="->",
                color=arrow_color,
                lw=2.2,
                shrinkA=2,
                shrinkB=2,
            ),
        )

    fig.suptitle(
        "Polymarket anomaly detection — five-layer pipeline (README §2)",
        fontsize=11,
        fontweight="bold",
        color="#333333",
        y=0.98,
    )
    ax.text(
        0.5,
        0.025,
        "Flow: top → bottom",
        ha="center",
        va="bottom",
        fontsize=9,
        color="#666666",
    )

    fig.patch.set_facecolor("white")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Draw five-layer vertical pipeline diagram (English, top to bottom)."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=root / "docs" / "images" / "pipeline_five_layers.png",
        help="Output image path (.png or .pdf)",
    )
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args()
    draw_pipeline(args.out, dpi=args.dpi)


if __name__ == "__main__":
    main()
