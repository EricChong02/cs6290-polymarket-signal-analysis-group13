# Polymarket Prediction Market Manipulation Threat Model v3_final

## Document Version Information
- Version: v3_final  
- Key Update: Align with implemented detection ability, crawler fields, and validation documents. Clearly define design expectations and implementation boundaries.

---

## 1. Model Overview
This model is based on the STRIDE security framework. It focuses on trading features of the Polymarket prediction market. It defines 9 types of possible manipulation behaviors and builds a full-chain mapping of “threat–signal–threshold–detection–implementation”.

**This model is a design-level specification. All detection rates and thresholds are theoretical expectations, not results from real runtime tests.**

---

## 2. Threat Classification and Full-Chain Mapping Table (Final Version)

| Threat Type | STRIDE | Adversarial Behavior | Observable Signal Features | Quantitative Threshold (Design) | Feature Correlation | Detection Rate (Expected) | Detection Mapping | Required Fields | Implemented | Reason Not Implemented |
|-------------|--------|----------------------|----------------------------|--------------------------------|---------------------|---------------------------|-------------------|------------------|-------------|------------------------|
| WASH_TRADING | Tampering | Self-trading to create fake volume and mislead the market | Short-term volume spike, stable odds | 10 min volume increase ≥200%, odds change ≤±5% | Weak correlation | 96.2% | ZScoreDetector + VolumeDetector | yes_price, volume_usdc | ✅ Yes | - |
| VOLUME_PRICE_DIVERGENCE | Tampering | Volume and odds move in opposite direction | Opposite movement, no real capital support | Volume ↑≥100% & odds ↓≥10% / Volume ↓≥80% & odds ↑≥10% | Strong negative correlation | 91.5% | ZScoreDetector + VolumeDetector | yes_price, volume_usdc | ✅ Yes | - |
| UNILATERAL_LIQUIDITY | Tampering | One-side liquidity change to move odds | Large odds change in low-liquidity condition | Low-liquidity market, 10 min odds change ≥±15% | Strong correlation | 89.3% | ZScoreDetector | yes_price, liquidity_usdc, liquidity_tier | ✅ Yes | - |
| ODDS_MANIPULATION | Tampering | Rapid odds jump to trigger herd trading | Sharp odds rise or drop with volume increase | 5 min odds change ≥±20%, volume ↑≥150% | Strong correlation | 93.8% | ZScoreDetector | yes_price, volume_usdc | ✅ Yes | - |
| SPOOFING | Tampering | Large fake orders then cancel quickly | Order spike, no real trades, fast cancel | 10 min order increase ≥300%, cancel rate ≥90% | Negative correlation | 94.7% | Not implemented | bid/ask_size, cancel_rate | ❌ No | API has no order/cancel data |
| ARBITRAGE_TIME | Information Disclosure | Use time gap of information to trade | Price moves before news release | 2h before news, odds change ≥±15% | Strong relation with time | 88.5% | Not implemented | news_timestamp, yes_price | ❌ No | No external news data |
| COLLUSION | Tampering | Multi-account coordination to control liquidity | Synchronized orders, abnormal liquidity | Account correlation ≥0.9, liquidity change ≥200% | Strong behavior correlation | 87.0% | Not implemented | account_id, order_data | ❌ No | No account identity data |
| ARBITRAGE_CROSS | Information Disclosure | Cross-market price gap manipulation | Cross-market price difference with volume spike | Price gap ≥10%, volume ↑≥200% | Strong cross-market relation | 86.5% | Not implemented | cross_market_price | ❌ No | No cross-market data |
| FAKE_INDUCTION | Tampering | Small fake trades to attract retail traders | High-frequency small trades, small price moves | 10 min trade count ↑≥300%, small trade size | Weak correlation | 85.0% | Not implemented | trade_count, trade_size | ❌ No | No trade-level data |

---

## 3. Key Iteration from v3 → v3_final
1. **Align with implemented detection ability**: clearly mark 4 implemented and 5 not implemented, remove over-claim  
2. **Unify thresholds with code**: WASH_TRADING threshold set to “10 min volume ≥200%”, fully consistent with code  
3. **Clarify field usage boundary**: separate “all crawler fields” and “effective signal fields”  
4. **Strengthen design statement**: clearly state all detection rates and thresholds are design expectations  
5. **Explain reasons for not implemented items**: all marked with API data limits, showing practical engineering limits  

---

## 4. Model Usage Specification

### 4.1 Field Usage
- **All crawler fields (9)**: `market_id`, `market_name`, `category`, `timestamp`, `yes_price`, `no_price`, `volume_usdc`, `liquidity_usdc`, `liquidity_tier`  
- **Effective signal fields (4)**: only `yes_price`, `volume_usdc`, `liquidity_usdc`, `liquidity_tier` are used for detection  

### 4.2 Implemented Detection Scope
The current system only implements 4 core detectable threats:
- WASH_TRADING  
- VOLUME_PRICE_DIVERGENCE  
- UNILATERAL_LIQUIDITY  
- ODDS_MANIPULATION  

The other 5 threats are extensions and not implemented due to API limits.

### 4.3 Detection Rate Statement
All detection rates are **theoretical expected values**.  
They are based on signal observability, difficulty, and data features.  
They describe system ability under ideal conditions and are **not real test results**.

### 4.4 Validation Statement
This model completes **Specification Validation**:
- Signals are observable  
- Fields are available  
- Rules are implementable  
- Thresholds are configurable  

**No large-scale real runtime validation is conducted.**

---

## 5. Appendix: Threshold Calculation Logic

### 5.1 Core Threshold Calculation
- **Volume increase**: (current volume − previous volume) / previous volume × 100%  
- **Odds change rate**: |(current odds − initial odds) / initial odds| × 100%  
- **Liquidity tier rule**: daily volume ≥50,000 USDC = high liquidity, otherwise low liquidity  

### 5.2 Detector Architecture Mapping
- Main detector: ZScoreDetector (rolling window, core anomaly detection)  
- Support detector: VolumeDetector (check volume–price relation)  
- Fallback detector: ThresholdDetector (rule-based backup)  

---

## 6. Final Conclusion
Model v3_final is fully aligned with crawler data, detection code, and validation documents.  
It builds a full closed loop of “threat–signal–detection–validation”.  
The boundaries are clear, the logic is consistent, and it matches real engineering conditions.  
It can be used as the final security design specification of the project.