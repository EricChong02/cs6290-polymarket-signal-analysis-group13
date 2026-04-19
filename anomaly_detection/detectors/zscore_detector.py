"""
动态 Z-Score 检测器（Primary 主检测器）
========================================
以动态滚动窗口计算赔率序列的 Z-score，当标准化偏差超过阈值时判定为异常。
这是成员2号的核心算法，融合了成员1号 anomaly_detector.py 的基础逻辑。
"""

import logging

import pandas as pd

from anomaly_detection.detectors.base import BaseDetector
from anomaly_detection.interfaces.config import IZScoreConfig
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


class ZScoreDetector(BaseDetector):
    """
    动态滚动 Z-Score 异常检测器。

    描述:
        基于滚动窗口计算价格序列的均值和标准差，得到每个数据点的 Z-score。
        当 |Z-score| 超过阈值时判定为异常，并结合成交量信息分类异常类型。
        窗口大小和阈值通过 IZScoreConfig 注入，支持 ParameterTuner 网格搜索调参。

    构造参数:
        config (IZScoreConfig) - 包含 window_size、z_threshold、min_data_points

    核心算法:
        1. rolling_mean = price.rolling(window_size).mean()
        2. rolling_std  = price.rolling(window_size).std()
        3. z_score = (price - rolling_mean) / rolling_std
        4. is_anomaly = |z_score| > z_threshold
        5. anomaly_type = _classify(price变化方向, volume变化方向)
    """

    def __init__(self, config: IZScoreConfig):
        self._config = config

    @property
    def name(self) -> str:
        return "ZScoreDetector"

    def _do_detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        执行动态 Z-Score 异常检测。

        输入:
            df (pd.DataFrame) - 标准化市场数据，必须包含 price, volume, market_id, timestamp 列

        输出:
            DetectionResult - 检测结果，包含:
                - is_anomaly: 是否存在异常
                - anomaly_type: 异常类型标签
                - confidence: 基于 Z-score 绝对值归一化的置信度
                - z_score: 最大异常点的 Z-score 值
                - detection_status: OK / INSUFFICIENT_DATA

        算法步骤:
            1. 检查数据点数量是否 >= min_data_points，不足则返回 INSUFFICIENT_DATA
            2. 计算 price 列的滚动均值（window=window_size）
            3. 计算 price 列的滚动标准差（window=window_size）
            4. 防除零检查：若 rolling_std 全为 0 或全为 NaN，返回 INSUFFICIENT_DATA
            5. 计算 Z-score 序列: (price - rolling_mean) / rolling_std
            6. 标记异常点: |z_score| > z_threshold
            7. 若存在异常点，调用 _classify() 判定异常类型
            8. 计算置信度: min(|max_z_score| / (z_threshold * 2), 1.0)
            9. 构建并返回 DetectionResult

        注意事项:
            - rolling 计算会产生前 window_size-1 个 NaN，这些点不参与异常判定
            - 标准差为零意味着窗口内价格完全不变，无法计算有意义的 Z-score
            - 置信度归一化公式确保 z_score 刚好等于阈值时置信度约为 0.5
        """
        window_size = self._config.window_size
        z_threshold = self._config.z_threshold
        min_data_points = self._config.min_data_points

        # 检查数据量是否足够
        if len(df) < min_data_points:
            logger.warning(f"Insufficient data points: {len(df)} < {min_data_points}")
            return DetectionResult(
                market_id=df["market_id"].iloc[0],
                timestamp=df["timestamp"].iloc[-1],
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.0,
                detection_status=DetectionStatus.INSUFFICIENT_DATA,
                fallback_reason="insufficient_data",
            )

        # 计算滚动均值和标准差
        rolling_mean = df["yes_price"].rolling(window=window_size, min_periods=min_data_points).mean()
        rolling_std = df["yes_price"].rolling(window=window_size, min_periods=min_data_points).std()

        # 检查标准差是否全为0或全为NaN
        valid_std = rolling_std.dropna()
        if valid_std.empty or (valid_std == 0).all():
            logger.warning("Standard deviation is zero or all NaN, cannot compute Z-score")
            return DetectionResult(
                market_id=df["market_id"].iloc[0],
                timestamp=df["timestamp"].iloc[-1],
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.0,
                detection_status=DetectionStatus.INSUFFICIENT_DATA,
                fallback_reason="zero_std_dev",
            )

        # 计算Z-score
        z_scores = (df["yes_price"] - rolling_mean) / rolling_std
        df["z_score"] = z_scores

        # 找到最大绝对值的Z-score
        max_z_idx = z_scores.abs().idxmax()
        max_z_score = z_scores.loc[max_z_idx]

        # 检查是否异常
        is_anomaly = abs(max_z_score) > z_threshold
        anomaly_type = AnomalyType.NORMAL
        confidence = 0.0

        if is_anomaly:
            # 分类异常类型
            anomaly_mask = abs(z_scores) > z_threshold
            anomaly_type = self._classify(df, anomaly_mask)
            # 计算置信度
            confidence = min(abs(max_z_score) / (z_threshold * 2), 1.0)

        return DetectionResult(
            market_id=df["market_id"].iloc[0],
            timestamp=df["timestamp"].iloc[-1],
            is_anomaly=is_anomaly,
            anomaly_type=anomaly_type,
            confidence=confidence,
            z_score=float(max_z_score),
            detection_status=DetectionStatus.OK,
        )

    def _classify(self, df: pd.DataFrame, anomaly_mask: pd.Series) -> AnomalyType:
        """
        根据价格和成交量的变化模式分类异常类型。

        输入:
            df           (pd.DataFrame) - 原始市场数据
            anomaly_mask (pd.Series)    - 布尔序列，True 表示该点被判定为异常

        输出:
            AnomalyType - 异常类型枚举值

        分类规则 (基于 threat_model_v3 9种威胁类型):
            1. 量增价稳（24h_volume激增≥200%但赔率变动≤±5%）→ WASH_TRADING（洗盘交易）
            2. 量价背离（量增≥100%且赔率跌≥10%/量缩≥80%且赔率涨≥10%）→ VOLUME_PRICE_DIVERGENCE
            3. 单边流动性操纵（低流动性环境下赔率变动≥±15%）→ UNILATERAL_LIQUIDITY
            4. 短期赔率爆炒（5min赔率变动≥±20%且成交量增≥150%）→ ODDS_MANIPULATION
            5. 以上均不匹配 → UNKNOWN

        注意事项:
            - 阈值来自 threat_model_v3 中的量化信号阈值
            - 使用 yes_price 作为主要赔率指标
            - 低流动性判定依赖 liquidity 列
        """
        # 获取异常时间段的数据
        anomaly_df = df[anomaly_mask]
        if anomaly_df.empty:
            return AnomalyType.NORMAL

        # 计算赔率变化率
        price_start = df["yes_price"].iloc[0]
        price_end = df["yes_price"].iloc[-1]
        price_change = abs(price_end - price_start) / price_start if price_start != 0 else 0

        # 计算成交量变化
        volume_mean = df["24h_volume"].mean()
        volume_anomaly_mean = anomaly_df["24h_volume"].mean()
        volume_ratio = volume_anomaly_mean / volume_mean if volume_mean != 0 else 0

        # 平均流动性
        avg_liquidity = df["liquidity"].mean()

        # threat_model_v3 阈值
        LOW_LIQUIDITY_THRESHOLD = 100.0

        # 分类逻辑 (基于 threat_model_v3 可观测信号)
        if volume_ratio >= 2.0 and price_change < 0.05:
            # 10min成交量增幅≥200%、赔率变动≤±5% → 洗盘交易
            return AnomalyType.WASH_TRADING
        elif avg_liquidity < LOW_LIQUIDITY_THRESHOLD and price_change > 0.15:
            # 单边流动性变动、赔率变动≥±15% → 单边流动性操纵
            return AnomalyType.UNILATERAL_LIQUIDITY
        elif volume_ratio >= 2.0 and price_change >= 0.10:
            # 量增且赔率大幅变动 → 量价背离
            return AnomalyType.VOLUME_PRICE_DIVERGENCE
        elif volume_ratio <= 0.2 and price_change >= 0.10:
            # 量缩≥80%且赔率涨≥10% → 量价背离
            return AnomalyType.VOLUME_PRICE_DIVERGENCE
        elif price_change >= 0.20 and volume_ratio >= 2.5:
            # 5min赔率变动≥±20%且成交量增≥150% → 短期赔率爆炒
            return AnomalyType.ODDS_MANIPULATION
        elif price_change >= 0.20:
            # 赔率大幅变动 → 短期赔率爆炒
            return AnomalyType.ODDS_MANIPULATION
        else:
            return AnomalyType.UNKNOWN
