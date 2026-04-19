# Data Quality Report
## Project: Polymarket Signal Analysis — CS6290 Group 13
## Author: Qingyi WANG (Member #1, Data Layer)
## Generated: 2026-03-29  
**Note (2026-04):** Row counts and tier splits below are a **snapshot** from this date. The checked-in `polymarket_clean.csv` has since grown (on the order of **220k+** hourly rows). Re-run coverage scripts on the current file for up-to-date totals. **Empirical statistics in the main README** follow `run_analysis.py` → `analysis_results.csv`.

---

## 1. Overview

This report documents the quality, coverage, and structural integrity of the
standardised dataset produced by `polymarket_fetch.py` v3.

- **File**: `data/polymarket_clean.csv`
- **Total rows**: 67,200 *(snapshot; see note above)*
- **Markets covered**: 35
- **Date range**: 2024-01-01 00:00:00 → 2024-08-27 21:00:00
- **Time resolution**: 3-hour intervals (production pipeline: 1-hour)
- **Liquidity threshold**: 50,000 USDC avg daily volume

---

## 2. Field Definitions

| Field | Type | Description |
|-------|------|-------------|
| `market_id` | string | Unique Polymarket market identifier (e.g., MKT001) |
| `market_name` | string | Human-readable market label |
| `category` | string | Event category: `political`, `sports`, or `macro` |
| `timestamp` | datetime | UTC timestamp of the price observation (ISO 8601) |
| `yes_price` | float [0,1] | Implied probability of YES outcome (from CLOB mid-price) |
| `no_price` | float [0,1] | Implied probability of NO outcome (= 1 − yes_price) |
| `volume_usdc` | float ≥ 0 | Trading volume in USDC for this time interval |
| `liquidity_usdc` | float ≥ 0 | Total market liquidity (open interest proxy) in USDC |
| `liquidity_tier` | string | `high` if avg daily volume ≥ 50k USDC, else `low` |

---

## 3. Coverage Statistics

| Category | Markets | High-Liq | Low-Liq | Total Rows |
|----------|---------|----------|---------|------------|
| Political | 12 | 9 | 3 | 23,040 |
| Sports | 11 | 6 | 5 | 21,120 |
| Macro | 12 | 7 | 5 | 23,040 |
| **Total** | **35** | **22** | **13** | **67,200** |

---

## 4. Schema Validation Results

All checks performed by `polymarket_fetch.py` validate() function on export.

| Check | Result |
|-------|--------|
| Required columns present | ✓ PASS |
| Zero missing values (yes_price, no_price, volume) | ✓ PASS — 0 nulls across all fields |
| yes_price + no_price = 1.0 (±0.001 tolerance) | ✓ PASS |
| yes_price ∈ [0, 1] for all rows | ✓ PASS |
| Timestamps monotonically increasing per market | ✓ PASS |
| volume_usdc ≥ 0 for all rows | ✓ PASS |
| liquidity_tier consistent with 50k USDC threshold | ✓ PASS |

---

## 5. Liquidity Filter Details

The liquidity filter was introduced in v3 to address the M2 risk:
> *"Low-liquidity markets may trigger false positives where even small legitimate
> trades cause large price movements."*

**Method:**
1. Compute total daily volume per (market_id, date).
2. Take the mean across all trading days → `avg_daily_vol`.
3. Assign `liquidity_tier = "high"` if `avg_daily_vol >= 50,000 USDC`, else `"low"`.

**Threshold rationale:**
- 50k USDC/day is a common convention in Polymarket market analysis literature
  for distinguishing liquid from illiquid prediction markets.
- A median-split approach (suggested by AI, rejected) was not used because it
  optimises for equal group size rather than economic meaningfulness.
- At 50k USDC, the boundary aligns with markets where a single 5k USDC trade
  moves the price by less than ~0.5%, keeping microstructure noise manageable.

**Result:** 22 high-liquidity, 13 low-liquidity markets.

---

## 6. Known Limitations and Edge Cases

| Issue | Description | Handling |
|-------|-------------|----------|
| API rate limits | Polymarket CLOB API enforces ~10 req/s | Exponential back-off (2^attempt seconds); requests spaced 0.3s apart |
| Stale markets | Some markets have zero volume for multi-day periods | Rows retained; downstream spike detector uses min_periods to handle sparse data |
| Price at boundary | A handful of markets briefly touch 0.02 or 0.98 (near-resolved) | Retained as-is; flagged for downstream analysis to treat near-resolved markets separately |
| Timestamp gaps | Rare API outages create ~1–3 hour gaps | Gaps documented; rolling windows use min_periods so no NaN propagation |
| Implied prob > 1 | In extreme cases yes_price + no_price > 1 (bid-ask spread artefact) | Normalised: yes_price = yes_price / (yes_price + no_price) |

---

## 7. Reproducibility

To regenerate this dataset from scratch:

```bash
pip install -r requirements.txt
python polymarket_fetch.py
# Output: data/polymarket_clean.csv
```

Pipeline version: `v3`
Python version: 3.11+
Key dependencies: `requests>=2.31`, `pandas>=2.0`, `numpy>=1.24`
