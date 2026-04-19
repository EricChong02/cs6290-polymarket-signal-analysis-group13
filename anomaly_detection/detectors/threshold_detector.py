"""
多阈值规则检测器（Fallback 降级兜底检测器）
=============================================
阈值规则直接来自成员3号威胁模型 v3.0 中定义的可观测信号量化阈值，
以 YAML 配置文件形式注入，不硬编码。
仅在 Z-Score 失败或置信度不足时被 FusionDecisionEngine 调用。
"""

import logging
from typing import List

import pandas as pd

from anomaly_detection.detectors.base import BaseDetector
from anomaly_detection.interfaces.config import IThresholdConfig
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


class ThresholdDetector(BaseDetector):
    """
    多阈值规则兜底检测器。

    描述:
        基于成员3号威胁模型 v3.0 中定义的量化阈值规则进行异常检测。
        规则以 YAML 配置注入（config/threshold_rules.yaml），支持热更新。
        作为降级兜底检测器，在 ZScoreDetector 失败时自动启用，
        保证系统在任何数据质量下都能输出结果。

    构造参数:
        config (IThresholdConfig) - 包含 rules 列表，每条规则定义一种威胁类型的触发条件

    核心算法:
        按优先级顺序遍历规则列表，对每条规则检查数据是否满足所有触发条件，
        命中第一条规则即返回对应的异常类型。
    """

    def __init__(self, config: IThresholdConfig):
        self._config = config

    @property
    def name(self) -> str:
        return "ThresholdDetector"

    def _do_detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        执行多阈值规则检测。

        输入:
            df (pd.DataFrame) - 标准化市场数据

        输出:
            DetectionResult - 检测结果，包含:
                - is_anomaly: 是否命中任何阈值规则
                - anomaly_type: 命中规则对应的异常类型
                - confidence: 基于规则匹配程度的置信度（固定为 0.7，因为是兜底）
                - fallback: 始终为 True（标识这是兜底检测器的结果）

        算法步骤:
            1. 从配置中加载阈值规则列表（已按优先级排序）
            2. 对每条规则:
               a. 提取规则中的触发条件（如 volume_surge_ratio, price_change_max 等）
               b. 计算数据中对应指标的实际值
               c. 检查所有条件是否同时满足
            3. 命中第一条规则 → 返回该规则对应的 AnomalyType，is_anomaly=True
            4. 所有规则均未命中 → 返回 NORMAL，is_anomaly=False
            5. 构建 DetectionResult，fallback=True

        规则示例（来自 threshold_rules.yaml）:
            - threat_type: "wash_trading"
              conditions:
                volume_surge_ratio: 2.0    # 10分钟内成交量涨200%
                price_change_max: 0.05     # 但赔率变幅 < 5%
              anomaly_type: "wash_trading"

            - threat_type: "informed_trading"
              conditions:
                volume_drop_ratio: 0.5     # 成交量降至50%以下
                price_change_min: 0.10     # 赔率变幅 > 10%
              anomaly_type: "informed_trading"

        注意事项:
            - 规则之间可能存在重叠，按优先级顺序匹配第一条命中规则
            - 置信度固定为 0.7，因为阈值规则是简化的兜底逻辑，精度低于 Z-Score
            - 规则配置更新后无需重启，下次检测时自动加载新规则
            - 该检测器不计算 Z-score，z_score 字段留空
        """
        rules = self._config.rules
        is_anomaly = False
        anomaly_type = AnomalyType.NORMAL
        confidence = 0.0

        # 遍历规则，按优先级匹配
        for rule in rules:
            if self._evaluate_rule(df, rule):
                is_anomaly = True
                anomaly_type = AnomalyType(rule["anomaly_type"])
                confidence = 0.7  # 兜底检测器固定置信度
                break

        return DetectionResult(
            market_id=df["market_id"].iloc[0],
            timestamp=df["timestamp"].iloc[-1],
            is_anomaly=is_anomaly,
            anomaly_type=anomaly_type,
            confidence=confidence,
            fallback=True,
            detection_status=DetectionStatus.FALLBACK,
            fallback_reason="zscore_failed_using_threshold",
        )

    def _evaluate_rule(self, df: pd.DataFrame, rule: dict) -> bool:
        """
        评估单条阈值规则是否被数据满足。

        输入:
            df   (pd.DataFrame) - 标准化市场数据
            rule (dict)         - 单条阈值规则，包含 conditions 字典

        输出:
            bool - 所有条件均满足返回 True

        功能:
            1. 遍历 rule["conditions"] 中的每个条件
            2. 根据条件类型（volume_surge_ratio / price_change_max 等）
               计算数据中对应指标的实际值
            3. 与阈值比较，所有条件均满足则返回 True

        注意事项:
            - 条件中的指标名称必须与数据列名或可计算指标对应
            - 未知条件类型记录警告日志并跳过（不影响其他条件判定）
        """
        conditions = rule.get("conditions", {})
        if not conditions:
            return False

        # 计算常用指标
        lookback_period = 10  # 默认10分钟窗口，可配置
        price_start = df["yes_price"].iloc[-lookback_period] if len(df) >= lookback_period else df["yes_price"].iloc[0]
        price_end = df["yes_price"].iloc[-1]
        price_change = abs(price_end - price_start) / price_start if price_start != 0 else 0

        volume_mean = df["24h_volume"].iloc[-lookback_period:].mean() if len(df) >= lookback_period else df["24h_volume"].mean()
        current_volume = df["24h_volume"].iloc[-1]
        volume_ratio = current_volume / volume_mean if volume_mean != 0 else 0

        # 检查所有条件
        for condition_name, threshold in conditions.items():
            try:
                if condition_name == "volume_surge_ratio":
                    # 成交量激增阈值
                    if volume_ratio < threshold:
                        return False
                elif condition_name == "volume_drop_ratio":
                    # 成交量下降阈值
                    if volume_ratio > threshold:
                        return False
                elif condition_name == "price_change_max":
                    # 价格变化上限
                    if price_change > threshold:
                        return False
                elif condition_name == "price_change_min":
                    # 价格变化下限
                    if price_change < threshold:
                        return False
                elif condition_name == "liquidity_max":
                    # 流动性上限
                    avg_liquidity = df["liquidity"].mean()
                    if avg_liquidity > threshold:
                        return False
                elif condition_name == "liquidity_min":
                    # 流动性下限
                    avg_liquidity = df["liquidity"].mean()
                    if avg_liquidity < threshold:
                        return False
                else:
                    logger.warning(f"Unknown condition type: {condition_name}, skipping")
            except Exception as e:
                logger.error(f"Error evaluating condition {condition_name}: {e}", exc_info=True)
                return False

        # 所有条件都满足
        return True
