"""
置信度计算器单元测试
====================
测试 ConfidenceCalculator 的核心功能。
目标覆盖率: 100%
"""

import pytest
from anomaly_detection.core.confidence_calculator import ConfidenceCalculator
from anomaly_detection.models.enums import AnomalyType


class TestConfidenceCalculator:
    """ConfidenceCalculator 测试用例类。"""

    @pytest.fixture
    def calculator(self):
        """提供测试用的置信度计算器实例。"""
        return ConfidenceCalculator(min_confidence=0.6)

    def test_calculate_final_confidence_agreed(self, calculator):
        """测试两检测器一致时的置信度计算。"""
        # 一致时应有加成
        conf = calculator.calculate_final_confidence(
            z_conf=0.8,
            v_conf=0.7,
            agreed=True
        )
        assert conf == min(max(0.8, 0.7) * 1.1, 1.0)
        assert conf >= 0.8

    def test_calculate_final_confidence_disagreed(self, calculator):
        """测试两检测器不一致时的置信度计算。"""
        # 不一致时应取高置信度的0.8倍
        conf = calculator.calculate_final_confidence(
            z_conf=0.8,
            v_conf=0.7,
            agreed=False
        )
        assert conf == 0.8 * 0.8  # 取胜出方0.8乘以0.8

    def test_calculate_final_confidence_single_detector(self, calculator):
        """测试只有一个检测器时的置信度计算。"""
        # 只有Z检测器
        conf_z = calculator.calculate_final_confidence(
            z_conf=0.8,
            v_conf=None,
            agreed=False
        )
        assert conf_z == 0.8 * 0.9  # 0.9倍惩罚

        # 只有V检测器
        conf_v = calculator.calculate_final_confidence(
            z_conf=None,
            v_conf=0.7,
            agreed=False
        )
        assert conf_v == 0.7 * 0.9

    def test_calculate_final_confidence_no_detectors(self, calculator):
        """测试没有有效检测器时的置信度计算。"""
        conf = calculator.calculate_final_confidence(
            z_conf=None,
            v_conf=None,
            agreed=False
        )
        assert conf == 0.0

    def test_calculate_final_confidence_bounds(self, calculator):
        """测试置信度边界值，确保在0-1之间。"""
        # 上限测试
        conf_high = calculator.calculate_final_confidence(
            z_conf=0.95,
            v_conf=0.9,
            agreed=True
        )
        assert conf_high <= 1.0
        assert conf_high >= 0.95  # 不低于原始最大值

        # 下限测试
        conf_low = calculator.calculate_final_confidence(
            z_conf=0.1,
            v_conf=0.2,
            agreed=False
        )
        assert conf_low >= 0.0

    def test_calculate_severity(self, calculator):
        """测试严重程度计算 (基于 threat_model_v3 9种威胁类型)。"""
        # 洗盘交易
        severity_wash = calculator.calculate_severity(
            anomaly_type=AnomalyType.WASH_TRADING,
            confidence=0.8
        )
        assert severity_wash == 0.8 * 1.0

        # 量价背离
        severity_divergence = calculator.calculate_severity(
            anomaly_type=AnomalyType.VOLUME_PRICE_DIVERGENCE,
            confidence=0.8
        )
        assert severity_divergence == 0.8 * 1.1

        # 单边流动性操纵 - 最严重
        severity_unilateral = calculator.calculate_severity(
            anomaly_type=AnomalyType.UNILATERAL_LIQUIDITY,
            confidence=0.8
        )
        assert severity_unilateral == min(0.8 * 1.3, 1.0)  # 0.8*1.3=1.04，但被上限1.0截断

        # 其他类型
        severity_other = calculator.calculate_severity(
            anomaly_type=AnomalyType.UNKNOWN,
            confidence=0.8
        )
        assert severity_other == 0.8 * 0.9

    def test_calculate_severity_with_zscore(self, calculator):
        """测试带有Z-score的严重程度计算。"""
        severity = calculator.calculate_severity(
            anomaly_type=AnomalyType.WASH_TRADING,
            confidence=0.8,
            z_score=3.0
        )
        # 基础分0.8 + 3.0/10=0.3 → 但上限0.2，所以总1.0
        assert severity == min(0.8 + 0.2, 1.0) == 1.0

    def test_calculate_severity_with_volume_ratio(self, calculator):
        """测试带有成交量比值的严重程度计算。"""
        severity = calculator.calculate_severity(
            anomaly_type=AnomalyType.WASH_TRADING,
            confidence=0.8,
            volume_ratio=2.5
        )
        # 基础分0.8 + |2.5-1|=1.5 → 上限0.2，总1.0
        assert severity == min(0.8 + 0.2, 1.0) == 1.0

    def test_calculate_severity_bounds(self, calculator):
        """测试严重程度边界值，确保不超过1.0。"""
        severity = calculator.calculate_severity(
            anomaly_type=AnomalyType.UNILATERAL_LIQUIDITY,
            confidence=0.9,
            z_score=5.0,
            volume_ratio=3.0
        )
        assert severity <= 1.0

    def test_needs_review(self, calculator):
        """测试是否需要人工复核的判断。"""
        # 低于阈值需要复核
        assert calculator.needs_review(0.5) is True
        # 等于阈值不需要
        assert calculator.needs_review(0.6) is False
        # 高于阈值不需要
        assert calculator.needs_review(0.7) is False
