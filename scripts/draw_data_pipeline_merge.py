#!/usr/bin/env python3
"""
Render data_scraper/README.md "Data Pipeline" diagram (Gamma / CLOB / Data → merge).

Usage:
    python scripts/draw_data_pipeline_merge.py
    python scripts/draw_data_pipeline_merge.py --out docs/images/data_pipeline_merge.png

Requires: matplotlib
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib import font_manager


def _configure_font() -> None:
    """Prefer CJK fonts for optional Chinese caption; English body uses sans-serif."""
    candidates = [
        "PingFang SC",
        "Heiti SC",
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in candidates:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            break
    else:
        plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def _rounded_box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    face: str,
    edge: str,
    lw: float = 1.4,
) -> None:
    rect = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.012",
        linewidth=lw,
        edgecolor=edge,
        facecolor=face,
    )
    ax.add_patch(rect)


def draw_data_pipeline_merge(
    out_path: Path,
    *,
    figsize: tuple[float, float] = (12.0, 10.0),
    dpi: int = 150,
) -> None:
    _configure_font()

    # README "Data Pipeline" section (ASCII art → figure)
    apis = [
        ("Gamma API (/markets)", "#E3F2FD", "#1565C0"),
        ("CLOB API (/prices-history)", "#E8F5E9", "#2E7D32"),
        ("Data API (/markets)", "#FFF3E0", "#E65100"),
    ]
    details = [
        "market metadata\n(id, name, category,\nyes_token_id)",
        "hourly yes_price per token\n{t: unix_ts, p: price}",
        "volume + liquidity\n(total USDC vol,\nopen interest)",
    ]

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    cols = [(0.04, 0.30), (0.35, 0.61), (0.66, 0.96)]  # (x0, x1) per column
    cx = [(a + b) / 2 for a, b in cols]

    # --- Top: API headers ---
    y_top, h_top = 0.78, 0.085
    for i, ((x0, x1), (title, fc, ec)) in enumerate(zip(cols, apis)):
        w = x1 - x0
        _rounded_box(ax, x0, y_top, w, h_top, face=fc, edge=ec, lw=1.8)
        ax.text(
            (x0 + x1) / 2,
            y_top + h_top / 2,
            title,
            ha="center",
            va="center",
            fontsize=11,
            fontweight="bold",
            color="#1a1a1a",
        )

    # Arrows: API → detail
    y_detail_top = 0.62
    h_detail = 0.14
    y_detail_bot = y_detail_top - h_detail
    for x0, x1 in cols:
        xc = (x0 + x1) / 2
        ax.annotate(
            "",
            xy=(xc, y_detail_top + 0.005),
            xytext=(xc, y_top - 0.008),
            arrowprops=dict(arrowstyle="->", color="#424242", lw=1.8),
        )

    # --- Middle: detail boxes ---
    for (x0, x1), text, (_, fc, ec) in zip(cols, details, apis):
        w = x1 - x0
        _rounded_box(ax, x0, y_detail_bot, w, h_detail, face="#FAFAFA", edge=ec, lw=1.2)
        ax.text(
            (x0 + x1) / 2,
            y_detail_bot + h_detail / 2,
            text,
            ha="center",
            va="center",
            fontsize=9,
            color="#333333",
            linespacing=1.25,
        )

    # --- Converging arrows → merge ---
    merge_y_top = 0.34
    merge_h = 0.065
    merge_x0, merge_x1 = 0.28, 0.72
    merge_cx = (merge_x0 + merge_x1) / 2
    merge_cy = merge_y_top + merge_h / 2

    merge_top_y = merge_y_top + merge_h  # top edge of merge box
    for xc in cx:
        ax.annotate(
            "",
            xy=(merge_cx, merge_top_y),
            xytext=(xc, y_detail_bot - 0.015),
            arrowprops=dict(
                arrowstyle="->",
                color="#616161",
                lw=1.5,
                connectionstyle="arc3,rad=0.0",
            ),
        )

    _rounded_box(
        ax,
        merge_x0,
        merge_y_top,
        merge_x1 - merge_x0,
        merge_h,
        face="#ECEFF1",
        edge="#455A64",
        lw=1.8,
    )
    ax.text(
        merge_cx,
        merge_cy,
        "merge + validate",
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color="#37474F",
    )

    # --- Arrow → output file ---
    out_y0, out_h = 0.10, 0.14
    out_cy = out_y0 + out_h / 2
    ax.annotate(
        "",
        xy=(merge_cx, out_y0 + out_h + 0.01),
        xytext=(merge_cx, merge_y_top - 0.01),
        arrowprops=dict(arrowstyle="->", color="#424242", lw=2.0),
    )

    _rounded_box(ax, 0.12, out_y0, 0.76, out_h, face="#E8EAF6", edge="#283593", lw=1.8)
    ax.text(
        0.5,
        out_cy + 0.028,
        "data/polymarket_clean.csv",
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color="#1A237E",
    )
    ax.text(
        0.5,
        out_cy - 0.032,
        "(9 fields, schema-validated, liquidity-tiered)",
        ha="center",
        va="center",
        fontsize=9.5,
        color="#424242",
    )

    ax.text(
        0.5,
        0.035,
        "data_scraper/README.md — Data Pipeline",
        ha="center",
        va="center",
        fontsize=9,
        color="#757575",
    )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Draw Gamma/CLOB/Data merge diagram (data_scraper README)."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("docs/images/data_pipeline_merge.png"),
        help="Output path (.png / .pdf / .svg)",
    )
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args()
    draw_data_pipeline_merge(args.out, dpi=args.dpi)


if __name__ == "__main__":
    main()
