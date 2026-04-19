"""
Threshold 检测器单元测试
========================
测试 ThresholdDetector 的核心功能，包括多阈值规则匹配、降级兜底等。
目标覆盖率: 100%
"""

import pytest

from anomaly_detection.detectors.threshold_detector import ThresholdDetector
from anomaly_detection.models.enums import AnomalyType, DetectionStatus


class TestThresholdDetector:
    """ThresholdDetector 测试用例类。"""

    def test_detect_wash_trading_rule(self, fake_threshold_config, sample_wash_trading_data):
        """
        测试洗盘交易规则匹配。

        验证点:
            - 成交量激增且价格稳定时正确匹配 wash_trading 规则
            - 返回对应的 AnomalyType
            - Threshold 检测器作为兜底检测器，detection_status 应为 FALLBACK
        """
        detector = ThresholdDetector(fake_threshold_config)
        result = detector.detect(sample_wash_trading_data)

        # Threshold 检测器始终标记为 fallback
        assert result.fallback is True
        # detection_status 应为 FALLBACK（这是 Threshold 检测器的设计）
        assert result.detection_status == DetectionStatus.FALLBACK
        # 应检测到洗盘交易异常
        assert result.is_anomaly == True
        assert result.anomaly_type == AnomalyType.WASH_TRADING

    def test_detect_no_rule_match(self, fake_threshold_config, sample_normal_data):
        """
        测试无规则匹配的情况。

        预期输出:
            - is_anomaly = False
            - anomaly_type = NORMAL
        """
        detector = ThresholdDetector(fake_threshold_config)
        result = detector.detect(sample_normal_data)

        assert result.is_anomaly is False
        assert result.anomaly_type == AnomalyType.NORMAL

    def test_evaluate_rule(self, fake_threshold_config, sample_wash_trading_data, sample_volume_price_divergence_data):
        """
        测试单条规则评估逻辑。

        验证点:
            - 所有条件满足时返回 True
            - 任一条件不满足时返回 False
        """
        detector = ThresholdDetector(fake_threshold_config)

        # 测试洗盘交易规则匹配
        wash_rule = fake_threshold_config.rules[0]
        assert detector._evaluate_rule(sample_wash_trading_data, wash_rule) is True

        # 测试量价背离规则匹配
        divergence_rule = fake_threshold_config.rules[1]
        assert detector._evaluate_rule(sample_volume_price_divergence_data, divergence_rule) is True

        # 测试规则不匹配的情况 (Milestone 1 核心字段)
        import pandas as pd
        from datetime import datetime, timedelta
        n = 10
        base_time = datetime(2026, 4, 6, 10, 0)
        normal_df = pd.DataFrame({
            "market_id": ["POLY_001"] * n,
            "timestamp": [base_time + timedelta(minutes=i) for i in range(n)],
            "yes_price": [0.5] * n,
            "no_price": [0.5] * n,
            "24h_volume": [1000] * n,
            "liquidity": [10000.0] * n,
            "category": ["Politics"] * n,
            "odds_change": [0.0] * n,
        })
        assert detector._evaluate_rule(normal_df, wash_rule) is False
        assert detector._evaluate_rule(normal_df, divergence_rule) is False

    def test_name_property(self, fake_threshold_config):
        """
        测试 name 属性。
        """
        detector = ThresholdDetector(fake_threshold_config)
        assert detector.name == "ThresholdDetector"
