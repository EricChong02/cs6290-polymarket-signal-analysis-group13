
import sys
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats

DATA_FILE    = Path("data/polymarket_clean.csv")
RESULTS_FILE = Path("data/analysis_results.csv")

# Anomaly threshold: |Δyes_price| in 1 hour > this value → spike
SPIKE_THRESH = 0.05

# "pre-news window": number of hourly rows before a spike to flag as pre-news
PRE_NEWS_WINDOW = 2   # 2 hours


def load_data() -> pd.DataFrame:
    if not DATA_FILE.exists():
        print(f"[ERROR] {DATA_FILE} not found. Run polymarket_fetch.py first.")
        sys.exit(1)
    df = pd.read_csv(DATA_FILE, parse_dates=["timestamp"])
    df = df.sort_values(["market_id", "timestamp"]).reset_index(drop=True)
    print(f"Loaded {len(df):,} rows  |  {df['market_id'].nunique()} markets")
    return df


def detect_spikes(df: pd.DataFrame) -> pd.DataFrame:
    """Add delta_yes and is_spike columns."""
    df = df.copy()
    df["delta_yes"] = df.groupby("market_id")["yes_price"].diff().abs()
    df["is_spike"]  = df["delta_yes"] > SPIKE_THRESH
    return df


def label_pre_news(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each spike, mark the PRE_NEWS_WINDOW rows immediately before it
    as is_pre_news = True. This simulates the idea that informed traders
    move the market just before a news event.
    """
    df = df.copy()
    df["is_pre_news"] = False

    for mkt_id, grp in df.groupby("market_id"):
        spike_idx = grp.index[grp["is_spike"]]
        for idx in spike_idx:
            pos = grp.index.get_loc(idx)
            start = max(0, pos - PRE_NEWS_WINDOW)
            pre_idx = grp.index[start:pos]
            df.loc[pre_idx, "is_pre_news"] = True

    return df


def compute_tier_stats(df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-liquidity-tier spike and pre-news stats."""
    results = []
    for tier in ["high", "low"]:
        sub = df[df["liquidity_tier"] == tier]
        n_markets = sub["market_id"].nunique()
        n_spikes  = sub["is_spike"].sum()
        n_pre     = sub["is_pre_news"].sum()
        n_rows    = len(sub)
        pre_news_rate = n_pre / max(n_rows, 1)

        results.append({
            "liquidity_tier":      tier,
            "n_markets":           n_markets,
            "n_rows":              n_rows,
            "n_spikes":            n_spikes,
            "n_pre_news_rows":     n_pre,
            "pre_news_rate":       round(pre_news_rate, 4),
        })

    return pd.DataFrame(results)


def run_significance_test(df: pd.DataFrame) -> tuple[float, float]:
    """
    Two-proportion z-test:
      p1 = pre-news rate in high-liq markets
      p2 = pre-news rate in low-liq markets
    Returns (z_stat, p_value).
    """
    def counts(tier):
        sub = df[df["liquidity_tier"] == tier]
        n   = len(sub)
        k   = sub["is_pre_news"].sum()
        return k, n

    k1, n1 = counts("high")
    k2, n2 = counts("low")

    if n1 == 0 or n2 == 0:
        return float("nan"), float("nan")

    p1, p2 = k1 / n1, k2 / n2
    p_pool = (k1 + k2) / (n1 + n2)
    se     = np.sqrt(p_pool * (1 - p_pool) * (1/n1 + 1/n2))

    if se == 0:
        return float("nan"), float("nan")

    z = (p1 - p2) / se
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))   # two-tailed
    return round(z, 4), round(p_value, 4)


def main():
    print("=" * 60)
    print("  Polymarket M3 Analysis – Liquidity Stratification Test")
    print("=" * 60)

    df = load_data()
    df = detect_spikes(df)
    df = label_pre_news(df)

    tier_stats = compute_tier_stats(df)
    z, p = run_significance_test(df)

    print("\n── Per-Tier Statistics ───────────────────────────────────")
    print(tier_stats.to_string(index=False))

    print(f"\n── Two-Proportion Z-Test ─────────────────────────────────")
    print(f"  Z-statistic : {z}")
    print(f"  P-value     : {p}")
    if not np.isnan(p):
        sig = "SIGNIFICANT  (p < 0.05)" if p < 0.05 else "not significant (p ≥ 0.05)"
        print(f"  Conclusion  : High-liq pre-news rate is {sig}")

    print("\n── Validation Summary ────────────────────────────────────")
    high = tier_stats[tier_stats["liquidity_tier"] == "high"].iloc[0]
    low  = tier_stats[tier_stats["liquidity_tier"] == "low"].iloc[0]
    print(f"  High-liq : {int(high.n_markets)} markets | {int(high.n_spikes)} spikes | "
          f"pre-news rate {high.pre_news_rate*100:.1f}%")
    print(f"  Low-liq  : {int(low.n_markets)} markets | {int(low.n_spikes)} spikes | "
          f"pre-news rate {low.pre_news_rate*100:.1f}%")
    if not np.isnan(p):
        print(f"  → p = {p}  {'✓ H1 supported' if p < 0.05 else '✗ H1 not supported'}")

    # save
    tier_stats["z_stat"]  = z
    tier_stats["p_value"] = p
    tier_stats.to_csv(RESULTS_FILE, index=False)
    print(f"\nResults saved to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
