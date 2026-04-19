# Threat–Detection Closed-Loop Validation Document

## 1. Closed-Loop Definition (Design Level, Not Runtime Experiment)
Threat model → Observable signals → Detection rules → Code implementation → Standard validation → Model iteration

## 2. Closed-Loop Execution Steps

### Step 1: Threat Modeling
Define 9 types of manipulation behaviors based on the STRIDE framework.

### Step 2: Signal Selection (Based on Real Crawler Fields)
From all 9 collected fields,  
select **effective signal fields for anomaly detection**:

- yes_price (odds, used to detect price changes)  
- volume_usdc (trading volume, used to detect volume spikes)  
- liquidity_usdc (liquidity, used to measure market depth)  
- liquidity_tier (liquidity level, used to reduce false positives)  

### Step 3: Detection Rule Design
1. Volume up, price stable (volume_usdc increase ≥200% but odds change ≤±5%) → WASH_TRADING  
2. Volume–price divergence (volume ↑≥100% and odds ↓≥10% / volume ↓≥80% and odds ↑≥10%) → VOLUME_PRICE_DIVERGENCE  
3. Unilateral liquidity manipulation (odds change ≥±15% under low-liquidity condition) → UNILATERAL_LIQUIDITY  
4. Short-term odds manipulation (5 min odds change ≥±20% and volume ↑≥150%) → ODDS_MANIPULATION  

### Step 4: Code Implementation
Member 2 implements a three-layer detector system:
1. ZScoreDetector (main)  
2. VolumeDetector (support)  
3. ThresholdDetector (fallback)  

The system uses a standardized detection pipeline to ensure stability and reproducibility:

1. Load market data into a DataFrame  
2. Run ZScore and Volume detectors in parallel  
3. Use a conflict resolver to check consistency of results  
4. Use a confidence calculator to combine outputs into a final score  
5. Calculate anomaly severity based on score and features  
6. Output final detection results and anomaly events  

This pipeline uses multi-detector consistency checks, conflict resolution, and confidence fusion.  
It reduces false positives from low-liquidity markets and avoids instability from a single detector.  
It achieves an engineering-level, structured, and reproducible risk validation process.

### Step 5: Standard Validation
Validation includes:
- Crawler fields can fully support signal inputs  
- Detection rules can map directly to code  
- Detection logic can run in a stable way  
- Analysis scope is based on real market data  

### Step 6: Model Iteration v3 → v3_final
- Remove threats that cannot be implemented  
- Strengthen liquidity tiering  
- Keep document and code consistent  

## 3. Closed-Loop Conclusion
The full chain from threat to detection forms a closed loop at the design level.  
All rules are traceable, verifiable, and implementable, with no false claims.