#!/usr/bin/env python3
"""
Draw the threat classification table from docs/threat_model_v3_final.md (English only).

Default: two panels — 4 implemented + 5 not implemented.
Optional: --full  nine-row summary table (abbreviated columns).

Usage:
    python scripts/draw_threat_model_table_en.py
    python scripts/draw_threat_model_table_en.py --full --out docs/images/threat_model_full_en.png

Requires: matplotlib
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt


def _short(text: str, max_len: int) -> str:
    t = text.strip().replace("\n", " ")
    if len(t) <= max_len:
        return t
    return t[: max_len - 1] + "…"


# From threat_model_v3_final.md §2 (authoritative)
IMPLEMENTED = [
    (
        "WASH_TRADING",
        "Tampering",
        "Self-trading, fake volume, mislead market",
        "ZScoreDetector + VolumeDetector",
        "10 min vol ≥+200%, odds Δ≤±5%",
    ),
    (
        "VOLUME_PRICE_DIVERGENCE",
        "Tampering",
        "Volume and odds move opposite",
        "ZScoreDetector + VolumeDetector",
        "Vol/odds rules per model",
    ),
    (
        "UNILATERAL_LIQUIDITY",
        "Tampering",
        "One-side liquidity moves odds",
        "ZScoreDetector",
        "Low-liq, 10 min odds Δ≥±15%",
    ),
    (
        "ODDS_MANIPULATION",
        "Tampering",
        "Rapid odds jump, herd trading",
        "ZScoreDetector",
        "5 min odds Δ≥±20%, vol ≥+150%",
    ),
]

NOT_IMPLEMENTED = [
    ("SPOOFING", "Tampering", "API has no order / cancel data"),
    ("ARBITRAGE_TIME", "Information Disclosure", "No external news timestamp data"),
    ("COLLUSION", "Tampering", "No account identity / order data"),
    ("ARBITRAGE_CROSS", "Information Disclosure", "No cross-market price data"),
    ("FAKE_INDUCTION", "Tampering", "No trade-level count / size data"),
]


def draw_compact(out_path: Path, dpi: int) -> None:
    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(14.0, 9.0),
        dpi=dpi,
        gridspec_kw={"height_ratios": [1.0, 1.15], "hspace": 0.38},
    )
    fig.patch.set_facecolor("white")
    fig.suptitle(
        "Polymarket Threat Model v3_final — Threat Classification (STRIDE)\n"
        "Design specification: expected detection rates are not runtime test results.",
        fontsize=12,
        fontweight="bold",
        color="#1a1a1a",
        y=0.98,
    )

    # --- Panel 1: Implemented (4)
    headers1 = ["Threat type", "STRIDE", "Adversarial behavior", "Detection mapping", "Key threshold (design)"]
    rows1 = [[r[0], r[1], r[2], r[3], r[4]] for r in IMPLEMENTED]
    ax1.axis("off")
    ax1.set_title("Implemented (4)", loc="left", fontsize=11, fontweight="bold", color="#0d5c2e", pad=8)
    tbl1 = ax1.table(
        cellText=rows1,
        colLabels=headers1,
        loc="upper center",
        cellLoc="left",
        colLoc="left",
    )
    tbl1.auto_set_font_size(False)
    tbl1.set_fontsize(8)
    tbl1.scale(1.0, 2.0)
    for (row, col), cell in tbl1.get_celld().items():
        if row == 0:
            cell.set_facecolor("#d4edda")
            cell.set_text_props(fontweight="bold")
        else:
            cell.set_facecolor("#f8fff8")
        cell.set_edgecolor("#aaaaaa")

    # --- Panel 2: Not implemented (5)
    headers2 = ["Threat type", "STRIDE", "Reason not implemented (data limit)"]
    rows2 = [[r[0], r[1], r[2]] for r in NOT_IMPLEMENTED]
    ax2.axis("off")
    ax2.set_title("Not implemented (5)", loc="left", fontsize=11, fontweight="bold", color="#8b2942", pad=8)
    tbl2 = ax2.table(
        cellText=rows2,
        colLabels=headers2,
        loc="upper center",
        cellLoc="left",
        colLoc="left",
    )
    tbl2.auto_set_font_size(False)
    tbl2.set_fontsize(8.5)
    tbl2.scale(1.0, 2.0)
    for (row, col), cell in tbl2.get_celld().items():
        if row == 0:
            cell.set_facecolor("#f8d7da")
            cell.set_text_props(fontweight="bold")
        else:
            cell.set_facecolor("#fffafa")
        cell.set_edgecolor("#aaaaaa")

    fig.text(
        0.5,
        0.02,
        "Source: docs/threat_model_v3_final.md §2  ·  Group 13 · CS6290",
        ha="center",
        fontsize=8,
        color="#666666",
    )
    plt.subplots_adjust(top=0.88, bottom=0.06, left=0.05, right=0.95)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")


def draw_full(out_path: Path, dpi: int) -> None:
    """Nine-row table: abbreviated adversarial + threshold + impl + reason."""
    all_rows = []
    for r in IMPLEMENTED:
        all_rows.append(
            [
                r[0],
                r[1],
                _short(r[2], 42),
                _short(r[4], 38),
                "Yes",
                "—",
            ]
        )
    for r in NOT_IMPLEMENTED:
        all_rows.append(
            [
                r[0],
                r[1],
                "—",
                "—",
                "No",
                _short(r[2], 40),
            ]
        )

    headers = [
        "Threat type",
        "STRIDE",
        "Adversarial behavior",
        "Quant. threshold (abbr.)",
        "Impl.",
        "Note / reason",
    ]
    fig, ax = plt.subplots(figsize=(16.0, 11.0), dpi=dpi)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    fig.suptitle(
        "Polymarket Threat Model v3_final — Full-chain mapping (9 threats, abbreviated)\n"
        "Expected detection rates omitted; see markdown for full table.",
        fontsize=11,
        fontweight="bold",
        y=0.98,
    )
    tbl = ax.table(
        cellText=all_rows,
        colLabels=headers,
        loc="center",
        cellLoc="left",
        colLoc="left",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(7)
    tbl.scale(1.0, 1.85)
    for (row, col), cell in tbl.get_celld().items():
        if row == 0:
            cell.set_facecolor("#e2e3e5")
            cell.set_text_props(fontweight="bold")
        elif row <= 4:
            cell.set_facecolor("#eef7ef")
        else:
            cell.set_facecolor("#fdeef1")
        cell.set_edgecolor("#bbbbbb")

    fig.text(
        0.5,
        0.02,
        "Source: docs/threat_model_v3_final.md §2",
        ha="center",
        fontsize=8,
        color="#666666",
    )
    plt.subplots_adjust(left=0.03, right=0.97, top=0.90, bottom=0.05)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--full",
        action="store_true",
        help="Draw one 9-row table (abbreviated columns) instead of 4+5 panels",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output path (.png)",
    )
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args()
    default_name = "threat_model_full_en.png" if args.full else "threat_model_compact_en.png"
    out = args.out or Path("docs/images") / default_name
    if args.full:
        draw_full(out, args.dpi)
    else:
        draw_compact(out, args.dpi)


if __name__ == "__main__":
    main()
