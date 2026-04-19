# Polymarket Signal Analysis — CS6290 Group 13

## Project Overview

Detect unusual odds movements on Polymarket empirically.
Identify market manipulation signals (wash trading, spoofing, informed trading)
through a data-driven pipeline covering 35+ markets across 8 months.

## Team Roles

| # | Role | Core Work |
|---|------|-----------|
| 1 | Data Layer | Polymarket data pipeline → `polymarket_fetch.py` |
| 2 | Detection Layer | Anomaly detection algorithm |
| 3 | Model/Validation Layer | Threat model, risk verification |
| 4 | Analysis Layer | Empirical analysis, statistical conclusions |
| 5 | Integration Layer | Final report, slides, delivery |

---

## Repository Structure

```
polymarket-signal-analysis/
│
├── polymarket_fetch.py          ← [Member 1] Data pipeline (v3 final)
├── run_analysis.py              ← [Member 1 + 4] Stratified validation
├── requirements.txt
│
├── data/
│   ├── polymarket_clean.csv     ← 35+ markets; row count varies (~220k+ hourly rows in current repo)
│   └── analysis_results.csv    ← per-tier stats + p-value (generated)
│
├── docs/
│   └── data_quality_report.md  ← Schema, coverage, validation results
│
└── evidence_pack/
    ├── M3_Evidence_Pack_EN.md
    └── M3_证据包_最终版.md
```

---

## Quickstart

```bash
pip install -r requirements.txt

# Step 1: Collect data from Polymarket APIs (takes ~10–20 min)
python polymarket_fetch.py

# Step 2: Run liquidity-stratified validation
python run_analysis.py
```

---

## Data Pipeline

```
Gamma API (/markets)           CLOB API (/prices-history)   Data API (/markets)
      │                                  │                          │
      ▼                                  ▼                          ▼
 market metadata             hourly yes_price per token    volume + liquidity
 (id, name, category,    ──►  {t: unix_ts, p: price}   +   (total USDC vol,
  yes_token_id)                                              open interest)
      │                                  │                          │
      └──────────────────────────────────┴──────────────────────────┘
                                         │
                                    merge + validate
                                         │
                                         ▼
                              data/polymarket_clean.csv
                          (9 fields, schema-validated, liquidity-tiered)
```

---

## Dataset Schema

| Field | Type | Description |
|-------|------|-------------|
| `market_id` | string | Polymarket condition ID |
| `market_name` | string | Market question (truncated to 80 chars) |
| `category` | string | `political` / `sports` / `macro` |
| `timestamp` | datetime (UTC) | ISO 8601, hourly interval |
| `yes_price` | float [0,1] | YES outcome implied probability |
| `no_price` | float [0,1] | 1 − yes_price |
| `volume_usdc` | float ≥ 0 | Estimated hourly volume (USDC) |
| `liquidity_usdc` | float ≥ 0 | Open interest proxy (USDC) |
| `liquidity_tier` | string | `high` (≥50k USDC/day) or `low` |

---

## Key Findings (M3) — `run_analysis.py` / `analysis_results.csv`

**`pre_news_rate`** = (rows flagged as pre-spike window) / (all hourly rows in tier). Spikes: `|Δyes_price| > 0.05`; pre-news window: **2** hours before each spike (`SPIKE_THRESH`, `PRE_NEWS_WINDOW` in `run_analysis.py`).

| Tier | Markets | Hourly rows | Spikes | Pre-news rows | pre_news_rate | high vs low (two-proportion Z) |
|------|---------|-------------|--------|---------------|---------------|----------------------------------|
| High-liquidity | 20 | 115,200 | 199 | 346 | 0.30% | p ≈ **0.061** (not significant at α = 0.05) |
| Low-liquidity | 19 | 109,440 | 169 | 283 | 0.26% | |

**Conclusion:** Under this metric and current CSV, tier pre-news **proportions** do not differ significantly at 0.05. Low-liquidity false-positive risk from thin books remains a **design** motivation for stricter thresholds; re-run `python run_analysis.py` after refreshing data to update the table.

---

## API Endpoints Used

| API | Base URL | Endpoints |
|-----|----------|-----------|
| Gamma | `https://gamma-api.polymarket.com` | `/markets` (discovery) |
| CLOB | `https://clob.polymarket.com` | `/prices-history` (time series) |
| Data | `https://data-api.polymarket.com` | `/markets/{id}` (volume/liquidity) |

No authentication required. Rate limits: Gamma 300 req/10s, CLOB 9000 req/10s.

---

## Milestones

| Milestone | Status | Key Deliverable |
|-----------|--------|-----------------|
| M1: Proposal & Plan | ✓ Done | Threat model v1, data schema defined |
| M2: Midway Evidence | ✓ Done | 30+ markets, false-positive risk identified |
| M3: Final Integration | ✓ Done | Liquidity filter, full dataset, validated conclusions |
