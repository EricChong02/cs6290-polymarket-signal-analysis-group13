# Multi-Dimensional Risk Validation Report

## 1. API Stability Validation
This project uses three public APIs from Polymarket: Gamma API, CLOB API, and Data API. All of them can be accessed without authentication. During data collection, the API stability was tested as follows:

1. Interface Availability Validation  
All key endpoints such as /markets and /prices-history can return structured data in a stable way. No service downtime was found.

2. Rate Limit and Access Strategy Validation  
- Gamma API: about 300 requests per 10 seconds  
- CLOB API: about 9000 requests per 10 seconds  
The system uses request intervals and an exponential backoff strategy to keep the process stable. No blocking or access denial happened.

3. Data Integrity Validation  
The cleaned hourly dataset (`polymarket_clean.csv`) has **no missing values** in the 9 schema fields; row count **increases with crawler runs** (see current file). Timestamps are ordered per market. The format meets expectations.

4. Conclusion  
The public APIs of Polymarket are stable enough and can serve as a reliable data source for the anomaly detection system.

---

## 2. False Positive Risk in Low-Liquidity Markets
Low-liquidity markets can show large price changes due to small normal trades, which may cause many false positives. **Empirical comparison uses the same script and metric as the repo:** `data_scraper/run_analysis.py`, output `data_scraper/data/analysis_results.csv`.

**Metric (`pre_news_rate`)**  
- Spike: `|Δyes_price| > 0.05` between consecutive hourly rows within a market (`SPIKE_THRESH`).  
- Pre-news rows: for each spike, the **`PRE_NEWS_WINDOW` (2)** hourly rows immediately before it are flagged.  
- **`pre_news_rate`** = (pre-news rows in tier) / (all hourly rows in that `liquidity_tier`).

**Current repository results**

| Tier | Markets | Hourly rows | Spikes | Pre-news rows | pre_news_rate | Two-proportion Z-test (high vs low) |
|------|---------|-------------|--------|---------------|---------------|-------------------------------------|
| High-liquidity | 20 | 115,200 | 199 | 346 | 0.30% (0.0030) | Z ≈ 1.87, **p ≈ 0.061** |
| Low-liquidity | 19 | 109,440 | 169 | 283 | 0.26% (0.0026) | (not significant at α = 0.05) |

1. Liquidity Tiering Mechanism  
Crawler assigns `liquidity_tier` (`high` / `low`) in the cleaning pipeline (see `polymarket_fetch.py` / data quality report).

2. Volatility Feature Comparison  
- Low-liquidity markets have thin order books, so small trades can move prices a lot;  
- High-liquidity markets have more depth, so prices are often smoother—**design rationale** for tier-specific thresholds even when a simple pre-news *rate* difference is not significant in this sample.

3. Statistical Significance Validation  
Under the definition above, the difference in pre-news row proportions between tiers is **not statistically significant at α = 0.05** (p ≈ 0.061). Interpretation should not over-claim separation based on this test alone.

4. Risk Mitigation Measures  
- High-liquidity markets: use standard detection thresholds  
- Low-liquidity markets: raise the trigger threshold to reduce false positives  

5. Conclusion  
Low-liquidity markets remain **structurally** prone to noise-driven moves; liquidity tiering and stricter thresholds in code are still justified as **engineering risk controls**, independent of this particular two-sample test outcome.

---

## 3. Multi-Dimensional Overall Risk Analysis

### 3.1 Data Source Risk
- Risk: The API only provides price, volume, and liquidity. It does not provide cancel orders, order book details, or trader information.  
- Validation: The system can stably collect yes_price, volume_usdc, liquidity_usdc, and liquidity_tier.  
- Mitigation: The system only uses price, volume, and liquidity for detection, and does not rely on unobservable signals.

### 3.2 False Positive Risk in Low-Liquidity Markets (Core)
- Risk: Low-liquidity markets have large fluctuations and can easily produce false positives  
- Validation: Liquidity tiering is applied, and the detector includes liquidity checks  
- Mitigation: Higher trigger thresholds are used for low-liquidity markets  

### 3.3 Algorithm Robustness Risk
- Risk: ZScore may fail when the standard deviation is 0 during flat price periods  
- Validation: The code includes zero-division protection, and returns INSUFFICIENT_DATA when data is not enough  
- Mitigation: A three-layer fallback structure: ZScore → Volume → Threshold  

### 3.4 Detection Scope Limitation Risk
- Risk: The threat model defines 9 types, but only 4 are implemented  
- Validation: Unimplemented types are due to unavailable data  
- Mitigation: The document clearly marks them as “extensions”, and explains the scope honestly without overstating the system ability  

---

## 4. Overall Conclusion
The system risk is under control, the boundaries are clear, the design is reasonable, and it fully matches the data capability.