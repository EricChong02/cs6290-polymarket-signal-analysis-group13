"""
冲突解决器单元测试
==================
测试 ConflictResolver 的核心功能，包括降级逻辑、加权投票等。
目标覆盖率: 100%
"""

import pytest
from datetime import datetime

from anomaly_detection.core.conflict_resolver import ConflictResolver
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult


class TestConflictResolver:
    """ConflictResolver 测试用例类。"""

    def _create_detection_result(self, is_anomaly: bool, confidence: float, anomaly_type: AnomalyType, status: DetectionStatus = DetectionStatus.OK):
        """辅助方法：创建测试用的 DetectionResult。"""
        return DetectionResult(
            market_id="POLY_001",
            timestamp=datetime.now(),
            is_anomaly=is_anomaly,
            anomaly_type=anomaly_type,
            confidence=confidence,
            detection_status=status,
            z_score=2.0 if is_anomaly else 0.5,
            volume_ratio=1.5,
        )

    def test_resolve_zscore_valid(self):
        """
        测试 Z-Score 有效时的正常流程。

        场景:
            - Z-Score: 有效结果
            - Volume: 有效结果
            - Threshold: 有效结果（但不使用）

        预期输出:
            - fallback = False
            - 返回融合后的结果
        """
        resolver = ConflictResolver(z_weight=0.65, v_weight=0.35)

        # 创建两个一致的正常结果
        z_result = self._create_detection_result(False, 0.8, AnomalyType.NORMAL)
        v_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)
        t_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)

        result, fallback = resolver.resolve(z_result, v_result, t_result)

        assert fallback is False
        assert result.is_anomaly is False
        assert result.confidence >= 0.8  # 一致时有加成

    def test_resolve_zscore_fallback(self):
        """
        测试 Z-Score 失败时的降级逻辑。

        场景:
            - Z-Score: None（失败）
            - Volume: None
            - Threshold: 有效结果

        预期输出:
            - fallback = True
            - 返回 Threshold 的结果
        """
        resolver = ConflictResolver()

        t_result = self._create_detection_result(True, 0.7, AnomalyType.WASH_TRADING)
        t_result.fallback = True

        result, fallback = resolver.resolve(None, None, t_result)

        assert fallback is True
        assert result.is_anomaly is True
        assert result.anomaly_type == AnomalyType.WASH_TRADING
        assert result.fallback is True

    def test_resolve_agree_normal(self):
        """
        测试两检测器一致判定为正常的情况。

        预期输出:
            - is_anomaly = False
            - confidence 获得加成
        """
        resolver = ConflictResolver()

        z_result = self._create_detection_result(False, 0.8, AnomalyType.NORMAL)
        v_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)
        t_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)

        result, fallback = resolver.resolve(z_result, v_result, t_result)

        assert result.is_anomaly is False
        assert result.confidence == min(max(0.8, 0.7) * 1.1, 1.0)  # 一致时有1.1倍加成

    def test_resolve_agree_anomaly(self):
        """
        测试两检测器一致判定为异常的情况。

        预期输出:
            - is_anomaly = True
            - confidence 获得加成
        """
        resolver = ConflictResolver()

        z_result = self._create_detection_result(True, 0.8, AnomalyType.WASH_TRADING)
        v_result = self._create_detection_result(True, 0.7, AnomalyType.WASH_TRADING)
        t_result = self._create_detection_result(True, 0.7, AnomalyType.WASH_TRADING)

        result, fallback = resolver.resolve(z_result, v_result, t_result)

        assert result.is_anomaly is True
        assert result.anomaly_type == AnomalyType.WASH_TRADING
        assert result.confidence == min(max(0.8, 0.7) * 1.1, 1.0)

    def test_resolve_conflict_zscore_wins(self):
        """
        测试冲突时 Z-Score 胜出的情况。

        场景:
            - Z-Score: is_anomaly=True, weight=0.65
            - Volume: is_anomaly=False, weight=0.35

        预期输出:
            - 加权分数 = 0.65 >= 0.5 → is_anomaly=True
        """
        resolver = ConflictResolver(z_weight=0.65, v_weight=0.35)

        z_result = self._create_detection_result(True, 0.8, AnomalyType.WASH_TRADING)
        v_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)
        t_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)

        result, fallback = resolver.resolve(z_result, v_result, t_result)

        assert result.is_anomaly is True
        # 置信度 = |0.65 - 0.5| * 2 = 0.3
        assert abs(result.confidence - 0.3) < 0.001

    def test_resolve_conflict_volume_wins(self):
        """
        测试冲突时 Volume 胜出的情况。

        场景:
            - Z-Score: is_anomaly=False, weight=0.5
            - Volume: is_anomaly=True, weight=0.5

        预期输出:
            - 加权分数 = 0.5 >= 0.5 → is_anomaly=True
        """
        resolver = ConflictResolver(z_weight=0.5, v_weight=0.5)

        z_result = self._create_detection_result(False, 0.8, AnomalyType.NORMAL)
        v_result = self._create_detection_result(True, 0.7, AnomalyType.WASH_TRADING)
        t_result = self._create_detection_result(True, 0.7, AnomalyType.WASH_TRADING)

        result, fallback = resolver.resolve(z_result, v_result, t_result)

        assert result.is_anomaly is True
        # 置信度 = |0.5 - 0.5| * 2 = 0.0
        assert abs(result.confidence - 0.0) < 0.001

    def test_should_fallback(self):
        """测试_should_fallback方法。"""
        resolver = ConflictResolver()

        # 测试None情况
        assert resolver._should_fallback(None) is True

        # 测试ERROR状态
        error_result = self._create_detection_result(False, 0.0, AnomalyType.NORMAL, DetectionStatus.ERROR)
        assert resolver._should_fallback(error_result) is True

        # 测试INSUFFICIENT_DATA状态
        insufficient_result = self._create_detection_result(False, 0.0, AnomalyType.NORMAL, DetectionStatus.INSUFFICIENT_DATA)
        assert resolver._should_fallback(insufficient_result) is True

        # 测试正常状态
        ok_result = self._create_detection_result(False, 0.8, AnomalyType.NORMAL, DetectionStatus.OK)
        assert resolver._should_fallback(ok_result) is False

        # 测试FALLBACK状态
        fallback_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL, DetectionStatus.FALLBACK)
        assert resolver._should_fallback(fallback_result) is False

    def test_weighted_vote(self):
        """测试_weighted_vote方法。"""
        resolver = ConflictResolver(z_weight=0.65, v_weight=0.35)

        # Z说异常，V说正常 → Z胜出
        z_result = self._create_detection_result(True, 0.8, AnomalyType.WASH_TRADING)
        v_result = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)

        is_anomaly, confidence, anomaly_type = resolver._weighted_vote(z_result, v_result)
        assert is_anomaly is True
        assert abs(confidence - 0.3) < 0.001
        assert anomaly_type == AnomalyType.WASH_TRADING

        # V说异常，Z说正常，权重相等 → V胜出（因为置信度更高的话）
        resolver_equal = ConflictResolver(z_weight=0.5, v_weight=0.5)
        z_result2 = self._create_detection_result(False, 0.7, AnomalyType.NORMAL)
        v_result2 = self._create_detection_result(True, 0.8, AnomalyType.VOLUME_PRICE_DIVERGENCE)

        is_anomaly2, confidence2, anomaly_type2 = resolver_equal._weighted_vote(z_result2, v_result2)
        assert is_anomaly2 is True
        assert abs(confidence2 - 0.0) < 0.001
        assert anomaly_type2 == AnomalyType.VOLUME_PRICE_DIVERGENCE
