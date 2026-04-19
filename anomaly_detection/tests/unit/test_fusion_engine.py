"""
融合决策引擎单元测试
====================
测试 FusionDecisionEngine 的核心功能。
目标覆盖率: 100%
"""

import pytest
from datetime import datetime
import pandas as pd

from anomaly_detection.core.fusion_engine import FusionDecisionEngine
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult


class TestFusionEngine:
    """FusionDecisionEngine 测试用例类。"""

    def test_detect_normal_flow(self, test_container, sample_normal_data):
        """测试正常检测流程。"""
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)
        result = engine.detect(sample_normal_data)

        assert result.status == DetectionStatus.OK
        assert result.market_id == "POLY_001"
        assert result.timestamp is not None

    def test_detect_empty_data(self, test_container):
        """测试空数据输入。"""
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)
        empty_df = pd.DataFrame()
        result = engine.detect(empty_df)

        assert result.status == DetectionStatus.ERROR
        assert "Empty input dataframe" in result.error_message

    def test_detect_with_fallback(self, test_container, sample_normal_data, mocker):
        """测试Z-Score失败时的降级流程。"""
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)

        # Mock Z-Score检测器抛出异常
        mocker.patch.object(test_container.primary_detector, 'detect', side_effect=Exception("Z-Score failed"))
        # Mock Threshold检测器返回正常结果
        mock_t_result = DetectionResult(
            market_id="POLY_001",
            timestamp=datetime.now(),
            is_anomaly=False,
            anomaly_type=AnomalyType.NORMAL,
            confidence=0.7,
            fallback=True,
            detection_status=DetectionStatus.FALLBACK
        )
        mocker.patch.object(test_container.fallback_detector, 'detect', return_value=mock_t_result)

        result = engine.detect(sample_normal_data)

        assert result.fallback is True
        assert result.detection_status == DetectionStatus.FALLBACK
        assert result.confidence == 0.7  # 兜底检测器的置信度

    def test_build_anomaly_events(self, test_container, sample_anomaly_data):
        """测试异常事件构建。"""
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)

        # 先执行检测获得结果
        detection_result = engine.detect(sample_anomaly_data)

        # 创建模拟的各检测器结果
        from anomaly_detection.models.result import DetectionResult
        z_result = DetectionResult(
            market_id="POLY_001",
            timestamp=datetime.now(),
            is_anomaly=True,
            anomaly_type=AnomalyType.VOLUME_PRICE_DIVERGENCE,
            confidence=0.8,
            z_score=3.0
        )
        v_result = DetectionResult(
            market_id="POLY_001",
            timestamp=datetime.now(),
            is_anomaly=True,
            anomaly_type=AnomalyType.VOLUME_PRICE_DIVERGENCE,
            confidence=0.7,
            volume_ratio=0.4
        )

        events = engine._build_anomaly_events(
            df=sample_anomaly_data,
            final_result=detection_result,
            z_result=z_result,
            v_result=v_result
        )

        if detection_result.is_anomaly:
            assert len(events) == 1
            event = events[0]
            assert event.market_id == "POLY_001"
            assert event.anomaly_type == detection_result.anomaly_type
            assert event.z_score == 3.0
            assert event.volume_ratio == 0.4
            assert "FusionDecisionEngine" in event.source
        else:
            assert len(events) == 0

    def test_detect_with_exception_handling(self, test_container, sample_normal_data, mocker):
        """测试异常处理机制，确保不会崩溃。"""
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)

        # Mock所有检测器都抛出异常
        mocker.patch.object(test_container.primary_detector, 'detect', side_effect=Exception("Z-Score failed"))
        mocker.patch.object(test_container.secondary_detector, 'detect', side_effect=Exception("Volume failed"))
        mocker.patch.object(test_container.fallback_detector, 'detect', side_effect=Exception("Threshold failed"))

        result = engine.detect(sample_normal_data)

        # 所有检测器都失败时应返回ERROR状态
        assert result.status == DetectionStatus.ERROR
        assert result.is_anomaly is False
