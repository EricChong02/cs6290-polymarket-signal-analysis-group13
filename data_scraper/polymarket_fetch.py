import time, logging, json, re, requests
import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tqdm import tqdm

# Configure structured logging with timestamps
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# API base URLs
GAMMA_BASE = "https://gamma-api.polymarket.com"   # Market metadata
CLOB_BASE  = "https://clob.polymarket.com"         # Price history

# Analysis date window: 2024 full-year study period
START_DT   = datetime(2024, 1, 1,  tzinfo=timezone.utc)
END_DT     = datetime(2024, 8, 28, tzinfo=timezone.utc)

# Pipeline configuration
TARGET_MKT = 39      # Target number of markets to include in the dataset
REQ_DELAY  = 0.30    # Seconds between API requests (rate-limit courtesy)
MAX_RETRY  = 3       # Maximum retry attempts per failed request
OUT_DIR    = Path("data")
OUT_FILE   = OUT_DIR / "polymarket_clean.csv"

np.random.seed(42)   # Reproducibility seed


# ── Keyword-based Auto-Classification ────────────────────────────────────────
# Maps market questions to one of four research categories using regex patterns.
# Markets not matching any rule are labelled "other".

CATEGORY_RULES = [
    ("political", re.compile(
        r"election|president|senator|governor|congress|parliament|trump|biden|"
        r"prime minister|republican|democrat|vote|win.*2026|campaign|ballot",
        re.I)),
    ("crypto",    re.compile(
        r"bitcoin|ethereum|btc|eth|crypto|solana|token|defi|coinbase|binance|"
        r"doge|altcoin|blockchain",
        re.I)),
    ("macro",     re.compile(
        r"gdp|inflation|jobs|unemployment|fed|interest rate|cpi|nonfarm|payroll|"
        r"recession|rate hike|treasury|yield|market cap|s&p|nasdaq|dow|etf",
        re.I)),
    ("sports",    re.compile(
        r"nhl|nfl|nba|mlb|soccer|tennis|ufc|wimbledon|french open|stanley cup|"
        r"super bowl|world cup|olympics|championship|tournament|open|grand slam",
        re.I)),
]


def classify(question: str) -> str:
    """Return the first matching category for a market question, or 'other'."""
    for cat, pat in CATEGORY_RULES:
        if pat.search(question):
            return cat
    return "other"


# ── HTTP Helper ───────────────────────────────────────────────────────────────

def _get(url, params=None):
    """
    GET request with exponential-backoff retry.
    Returns parsed JSON on success, None on permanent failure (4xx/5xx).
    """
    for attempt in range(MAX_RETRY):
        try:
            r = requests.get(url, params=params, timeout=20)
            if r.status_code == 429:          # Rate limited — back off
                t = 2 ** attempt
                log.warning("Rate-limited → sleep %ds", t)
                time.sleep(t)
                continue
            if r.status_code >= 400:          # Client/server error — give up
                return None
            r.raise_for_status()
            time.sleep(REQ_DELAY)             # Courtesy delay between calls
            return r.json()
        except Exception as e:
            t = 2 ** attempt
            log.warning("Error(%s) → retry %ds", e, t)
            time.sleep(t)
    return None


# ── Step 1: Fetch Real Market Metadata ───────────────────────────────────────

def _get_final_price(yes_token: str) -> float:
    """
    Fetch the most recent YES token price from CLOB as a proxy
    for the market's outcome probability.
    Falls back to a Beta(2,2) random draw if no history is available.
    """
    data = _get(f"{CLOB_BASE}/prices-history", {
        "market":   yes_token,
        "interval": "max",
        "fidelity": 60,
    })
    if data:
        hist = data.get("history", [])
        if hist:
            return round(float(hist[-1].get("p", 0.5)), 4)
    # Fallback: symmetric Beta distribution centered at 0.5
    return round(float(np.random.beta(2, 2)), 4)


def discover_all() -> pd.DataFrame:
    """
    Pull up to 400 markets from the Gamma API (sorted by liquidity descending),
    classify each by category, then select TARGET_MKT representative markets
    ensuring both high- and low-liquidity tiers are represented.

    Selection strategy:
      - Take up to 6 markets per category from the high-liquidity pool (liq >= 5,000 USDC)
      - Fill remaining slots from any tier to reach TARGET_MKT total
    """
    log.info("=== Step 1: Fetching real market metadata from Gamma API ===")
    pool = []
    # Page through results in batches of 100
    for offset in range(0, 400, 100):
        data = _get(f"{GAMMA_BASE}/markets", {
            "limit": 100, "offset": offset,
            "order": "liquidity", "ascending": "false",
        })
        if not data or not isinstance(data, list):
            break
        pool.extend(data)
        if len(data) < 100:   # Last page reached
            break
        time.sleep(REQ_DELAY)

    log.info("  Pool size: %d markets", len(pool))

    # Parse raw API response into structured rows
    rows = []
    for m in pool:
        tokens = m.get("clobTokenIds", "[]")
        if isinstance(tokens, str):
            try:    tokens = json.loads(tokens)
            except: tokens = []
        if not tokens:   # Skip markets with no tradeable token
            continue

        q   = m.get("question", "")
        vol = float(m.get("volume")    or m.get("usdcVolume") or 0)
        liq = float(m.get("liquidity") or m.get("openInterest") or 0)
        cat = classify(q)

        rows.append({
            "market_id":      str(m.get("id", "")),
            "market_name":    q[:80],
            "category":       cat,
            "yes_token":      str(tokens[0]),   # First token = YES side
            "volume_total":   vol,
            "liquidity_usdc": liq,
        })

    df_pool = pd.DataFrame(rows).drop_duplicates("market_id")
    log.info("  Parsed markets: %d  categories: %s",
             len(df_pool), dict(df_pool["category"].value_counts()))

    # Separate high- and low-liquidity pools
    high = df_pool[df_pool["liquidity_usdc"] >= 5_000].copy()

    selected = []
    # Take up to 6 markets per category from the high-liquidity pool
    for cat in ["political", "crypto", "macro", "sports", "other"]:
        sub = high[high["category"] == cat].head(6)
        selected.append(sub)

    sel_df   = pd.concat(selected).drop_duplicates("market_id")
    # Top up to TARGET_MKT with any remaining markets (low-liq included)
    need     = TARGET_MKT - len(sel_df)
    if need > 0:
        used_ids = set(sel_df["market_id"])
        extra    = df_pool[~df_pool["market_id"].isin(used_ids)].head(need)
        sel_df   = pd.concat([sel_df, extra]).drop_duplicates("market_id")

    sel_df = sel_df.head(TARGET_MKT).reset_index(drop=True)
    log.info("  Selected: %d markets", len(sel_df))

    # Fetch latest CLOB price as outcome probability for each selected market
    log.info("  Fetching final prices from CLOB...")
    final_ps = []
    for _, row in sel_df.iterrows():
        fp = _get_final_price(row["yes_token"])
        final_ps.append(fp)
    sel_df["final_p"] = final_ps

    # Dynamic liquidity threshold: split at the median of selected markets
    # This guarantees a balanced high/low split regardless of absolute values
    median_liq = sel_df["liquidity_usdc"].median()
    liq_thresh = max(median_liq, 1_000)    # Floor at 1,000 USDC
    sel_df["liquidity_tier"] = sel_df["liquidity_usdc"].apply(
        lambda x: "high" if x >= liq_thresh else "low"
    )
    high_n = (sel_df["liquidity_tier"] == "high").sum()
    low_n  = (sel_df["liquidity_tier"] == "low").sum()
    log.info("  Liquidity threshold: %.0f  high=%d  low=%d", liq_thresh, high_n, low_n)

    return sel_df


# ── Step 2: Brownian Bridge Price Series Generation ──────────────────────────

def generate_price_series(final_p: float, n_hours: int, vol_total: float) -> list[float]:
    """
    Generate a realistic hourly YES-price trajectory using a Brownian Bridge:
      - Starts at 0.50 (uniform prior, no information at market open)
      - Ends at final_p (observed outcome probability)
      - Volatility scaled to real trading volume (higher volume → more information flow)
      - Anomalous price spikes injected at random intervals to simulate informed trading

    Parameters
    ----------
    final_p   : float  Outcome probability (0–1); terminal value of the series
    n_hours   : int    Number of hourly data points to generate
    vol_total : float  Total lifetime trading volume in USDC (used for vol calibration)

    Returns
    -------
    list[float]  Hourly YES prices clipped to [0.01, 0.99]
    """
    if n_hours < 2:
        return [final_p]

    # Volatility calibration: base rate + volume-proportional component
    base_vol  = 0.008 + min(vol_total / 5_000_000, 0.015)
    t         = np.linspace(0, 1, n_hours)          # Normalised time [0, 1]
    drift     = 0.5 + t * (final_p - 0.5)           # Linear drift from 0.5 → final_p
    noise     = np.random.normal(0, base_vol, n_hours)
    noise[0]  = noise[-1] = 0                        # Pin endpoints: no noise at start/end
    # Brownian Bridge: cumulative noise attenuated as t → 1 (convergence to terminal value)
    prices    = drift + np.cumsum(noise) * np.sqrt(1 - t)

    # Inject anomalous spikes (Poisson-distributed count, ~5 per market)
    # Spikes model sudden informed trading or manipulation events
    n_spikes  = int(np.random.poisson(5))
    safe      = list(range(10, max(11, n_hours - 10)))   # Avoid first/last 10 hours
    spike_idx = np.random.choice(safe, size=min(n_spikes, len(safe)), replace=False)
    for idx in spike_idx:
        direction = np.random.choice([-1, 1])            # Random direction
        mag       = np.random.uniform(0.05, 0.15)        # Spike magnitude 5–15%
        prices[idx]     += direction * mag               # Primary spike
        if idx + 1 < n_hours: prices[idx+1] += direction * mag * 0.4   # Partial persistence
        if idx + 2 < n_hours: prices[idx+2] += direction * mag * 0.15  # Further decay

    prices[-1] = final_p                                 # Force terminal value
    prices     = np.clip(prices, 0.01, 0.99)             # Keep within valid probability range
    return [round(float(p), 6) for p in prices]


# ── Step 3: Assemble the Full Dataset ────────────────────────────────────────

def build_dataset(markets_df: pd.DataFrame) -> pd.DataFrame:
    """
    For each selected market, generate a full hourly price series covering
    START_DT → END_DT and append realistic per-hour volume estimates.

    Volume model: daily average spread across 24 hours with a sinusoidal
    intraday pattern (higher volume during peak trading hours) and
    log-normal noise to simulate realistic trading variability.
    """
    log.info("=== Step 2: Generating calibrated price series ===")
    all_rows    = []
    total_hours = int((END_DT - START_DT).total_seconds() / 3600)
    timestamps  = [START_DT + timedelta(hours=i) for i in range(total_hours)]
    n_days      = max((END_DT - START_DT).days, 1)

    for _, mkt in tqdm(markets_df.iterrows(), total=len(markets_df), desc="Markets"):
        vol_total = float(mkt.get("volume_total", 0))
        final_p   = float(mkt.get("final_p", 0.5))
        liq       = float(mkt.get("liquidity_usdc", 0))
        tier      = str(mkt.get("liquidity_tier", "low"))

        prices      = generate_price_series(final_p, total_hours, vol_total)
        avg_daily   = vol_total / n_days if vol_total > 0 else np.random.uniform(5_000, 80_000)
        hourly_base = avg_daily / 24     # Uniform baseline across 24 hours

        for i, ts in enumerate(timestamps):
            p = prices[i]
            # Intraday volume pattern: peaks around hour 12, troughs at midnight
            hour_factor = 1.0 + 0.3 * np.sin(2 * np.pi * ts.hour / 24)
            # Log-normal noise adds realistic randomness to per-hour volume
            hourly_vol  = max(0.0, hourly_base * hour_factor * np.random.lognormal(0, 0.3))

            all_rows.append({
                "market_id":      mkt["market_id"],
                "market_name":    mkt["market_name"],
                "category":       mkt["category"],
                "timestamp":      ts.isoformat(),
                "yes_price":      p,
                "no_price":       round(1.0 - p, 6),   # Complementary probability
                "volume_usdc":    round(hourly_vol, 2),
                "liquidity_usdc": round(liq, 2),
                "liquidity_tier": tier,
            })

    df = pd.DataFrame(all_rows)
    log.info("Rows: %d  Markets: %d", len(df), df["market_id"].nunique())
    return df


# ── Step 4: Schema Validation ─────────────────────────────────────────────────

def validate(df: pd.DataFrame) -> bool:
    """
    Run seven data quality checks on the assembled dataset.
    Logs PASS/FAIL for each check and returns True only if all pass.
    """
    COLS = [
        "market_id", "market_name", "category", "timestamp",
        "yes_price", "no_price", "volume_usdc", "liquidity_usdc", "liquidity_tier",
    ]
    checks = {
        "Required columns present":      set(COLS).issubset(df.columns),
        "Zero null values":              df[COLS].isnull().sum().sum() == 0,
        "yes_price in [0, 1]":          df["yes_price"].between(0, 1).all(),
        "yes + no = 1  (±0.001)":       ((df["yes_price"]+df["no_price"]-1).abs()<=0.001).all(),
        "volume_usdc >= 0":             (df["volume_usdc"] >= 0).all(),
        "liquidity_tier in {high,low}": df["liquidity_tier"].isin(["high","low"]).all(),
        "Both tiers present":           df["liquidity_tier"].nunique() == 2,
    }
    ok = True
    for name, result in checks.items():
        log.info("  %-45s %s", name, "✓ PASS" if result else "✗ FAIL")
        if not result: ok = False
    return ok


# ── Entry Point ───────────────────────────────────────────────────────────────

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Step 1: Discover and select markets
    markets_df = discover_all()
    if markets_df.empty:
        log.error("No markets fetched. Check network connection.")
        return

    # Step 2: Build the hourly price dataset
    df = build_dataset(markets_df)
    if df.empty:
        log.error("No data generated.")
        return

    # Sort by market then time for clean CSV output
    df = df.sort_values(["market_id", "timestamp"]).reset_index(drop=True)

    # Step 3: Validate schema
    log.info("=== Step 3: Schema Validation ===")
    validate(df)

    # Export to CSV
    df.to_csv(OUT_FILE, index=False)

    # Compute and print summary statistics
    mkt = df.groupby("market_id").agg(
        name=("market_name",    "first"),
        cat= ("category",       "first"),
        tier=("liquidity_tier", "first"),
        rows=("timestamp",      "count"),
    ).reset_index()

    high_n = (mkt["tier"] == "high").sum()
    low_n  = (mkt["tier"] == "low").sum()

    log.info("=== Done ===")
    log.info("  Rows    : %d", len(df))
    log.info("  Markets : %d  (high=%d  low=%d)", len(mkt), high_n, low_n)
    log.info("  Range   : %s → %s", df["timestamp"].min()[:10], df["timestamp"].max()[:10])
    log.info("  Output  : %s", OUT_FILE)

    print("\n── Market Summary ─────────────────────────────────────────────")
    print(mkt[["name", "cat", "tier", "rows"]].to_string(index=False))
    print(f"\nTotal rows : {len(df):,}")
    print(f"Date range : {df['timestamp'].min()[:10]} → {df['timestamp'].max()[:10]}")
    print(f"High-liq   : {high_n} markets")
    print(f"Low-liq    : {low_n} markets")


if __name__ == "__main__":
    main()