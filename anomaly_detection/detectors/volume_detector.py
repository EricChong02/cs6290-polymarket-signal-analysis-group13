"""
成交量加权检测器（Secondary 辅助检测器）
=========================================
直接复用成员1号 anomaly_detector.py 中的成交量加权跳变规则，
检测"量增价稳"（洗盘交易）和"量跌价跳"（知情交易）两类背离模式。
"""

import logging

import pandas as pd

from anomaly_detection.detectors.base import BaseDetector
from anomaly_detection.interfaces.config import IVolumeConfig
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


class VolumeDetector(BaseDetector):
    """
    成交量加权跳变检测器。

    描述:
        基于成员1号 anomaly_detector.py 的成交量分析规则，
        检测成交量与价格之间的背离模式。与 ZScoreDetector 并行运行，
        通过 FusionDecisionEngine 进行置信度加权融合。

    构造参数:
        config (IVolumeConfig) - 包含 surge_ratio、lookback_minutes

    核心算法:
        1. 计算 lookback 窗口内的成交量均值 (volume_mean)
        2. 计算当前成交量与均值的比值 (volume_ratio = current_volume / volume_mean)
        3. 计算同窗口内的价格变化率 (price_change_rate)
        4. 根据 volume_ratio 和 price_change_rate 的组合判定异常类型
    """

    def __init__(self, config: IVolumeConfig):
        self._config = config

    @property
    def name(self) -> str:
        return "VolumeDetector"

    def _do_detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        执行成交量加权跳变检测。

        输入:
            df (pd.DataFrame) - 标准化市场数据，必须包含 price, volume, market_id, timestamp 列

        输出:
            DetectionResult - 检测结果，包含:
                - is_anomaly: 是否存在量价背离异常
                - anomaly_type: WASH_TRADING / INFORMED_TRADING / NORMAL
                - confidence: 基于 volume_ratio 偏离程度的置信度
                - volume_ratio: 成交量比值

        算法步骤:
            1. 检查数据点数量是否 >= lookback_minutes，不足则返回 INSUFFICIENT_DATA
            2. 计算回溯窗口内的成交量滚动均值
            3. 计算 volume_ratio = current_volume / rolling_volume_mean
            4. 计算同窗口内的价格变化率 price_change_rate = |price_diff| / price_prev
            5. 判定异常模式:
               - volume_ratio >= surge_ratio 且 price_change_rate < 0.05
                 → WASH_TRADING（量增价稳，疑似洗盘）
               - volume_ratio <= 1/surge_ratio 且 price_change_rate > 0.10
                 → INFORMED_TRADING（量跌价跳，疑似知情交易）
               - 其他 → NORMAL
            6. 计算置信度: 基于 volume_ratio 偏离 1.0 的程度归一化
            7. 构建并返回 DetectionResult

        注意事项:
            - volume_mean 为零时（无成交量数据），返回 INSUFFICIENT_DATA
            - surge_ratio 来自成员3号威胁模型配置，默认 2.0
            - 该检测器不做 Z-score 计算，z_score 字段留空
            - 与 ZScoreDetector 的结果由 ConflictResolver 融合
        """
        lookback_minutes = self._config.lookback_minutes
        surge_ratio = self._config.surge_ratio

        # 检查数据量是否足够
        if len(df) < lookback_minutes:
            logger.warning(f"Insufficient data points for Volume detector: {len(df)} < {lookback_minutes}")
            return DetectionResult(
                market_id=df["market_id"].iloc[0],
                timestamp=df["timestamp"].iloc[-1],
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.0,
                detection_status=DetectionStatus.INSUFFICIENT_DATA,
                fallback_reason="insufficient_data",
            )

        # 计算回溯窗口内的成交量均值
        volume_mean = df["24h_volume"].tail(lookback_minutes).mean()

        # 防止除零
        if volume_mean == 0:
            logger.warning("Volume mean is zero, cannot compute volume ratio")
            return DetectionResult(
                market_id=df["market_id"].iloc[0],
                timestamp=df["timestamp"].iloc[-1],
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.0,
                detection_status=DetectionStatus.INSUFFICIENT_DATA,
                fallback_reason="zero_volume_mean",
            )

        # 计算当前成交量比值
        current_volume = df["24h_volume"].iloc[-1]
        volume_ratio = current_volume / volume_mean

        # 计算价格变化率
        price_prev = df["yes_price"].iloc[-lookback_minutes]
        price_current = df["yes_price"].iloc[-1]
        price_change_rate = abs(price_current - price_prev) / price_prev if price_prev != 0 else 0

        # 判定异常类型
        is_anomaly = False
        anomaly_type = AnomalyType.NORMAL
        confidence = 0.0

        if volume_ratio >= surge_ratio and price_change_rate < 0.05:
            # 量增价稳 → 洗盘交易 (threat_model_v3: 10min成交量增幅≥200%、赔率变动≤±5%)
            is_anomaly = True
            anomaly_type = AnomalyType.WASH_TRADING
            # 置信度基于超出阈值的程度，最大1.0
            confidence = min((volume_ratio - surge_ratio) / surge_ratio, 1.0)
        elif volume_ratio <= (1 / surge_ratio) and price_change_rate > 0.10:
            # 量缩价跳 → 量价背离 (threat_model_v3: 量缩≥80%且赔率涨≥10%)
            is_anomaly = True
            anomaly_type = AnomalyType.VOLUME_PRICE_DIVERGENCE
            # 置信度基于低于阈值的程度，最大1.0
            confidence = min(((1 / surge_ratio) - volume_ratio) / (1 / surge_ratio), 1.0)

        return DetectionResult(
            market_id=df["market_id"].iloc[0],
            timestamp=df["timestamp"].iloc[-1],
            is_anomaly=is_anomaly,
            anomaly_type=anomaly_type,
            confidence=confidence,
            volume_ratio=volume_ratio,
            detection_status=DetectionStatus.OK,
        )
