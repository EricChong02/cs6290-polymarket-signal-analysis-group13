"""
Volume 检测器单元测试
====================
测试 VolumeDetector 的核心功能，包括成交量加权规则、分类逻辑等。
目标覆盖率: 100%
"""

import pytest

from anomaly_detection.detectors.volume_detector import VolumeDetector
from anomaly_detection.models.enums import AnomalyType, DetectionStatus


class TestVolumeDetector:
    """VolumeDetector 测试用例类。"""

    def test_detect_normal_data(self, fake_volume_config, sample_normal_data):
        """
        测试正常数据检测。

        预期输出:
            - is_anomaly = False
            - anomaly_type = NORMAL
            - detection_status = OK
        """
        detector = VolumeDetector(fake_volume_config)
        result = detector.detect(sample_normal_data)

        assert result.is_anomaly is False
        assert result.anomaly_type == AnomalyType.NORMAL
        assert result.detection_status == DetectionStatus.OK

    def test_detect_wash_trading(self, fake_volume_config, sample_wash_trading_data):
        """
        测试洗盘交易检测（量增价稳）。

        输入:
            - 成交量激增 200%
            - 价格变化 < 5%

        预期输出:
            - is_anomaly = True
            - anomaly_type = WASH_TRADING
        """
        detector = VolumeDetector(fake_volume_config)
        result = detector.detect(sample_wash_trading_data)

        assert result.is_anomaly is True
        assert result.anomaly_type == AnomalyType.WASH_TRADING
        assert result.detection_status == DetectionStatus.OK
        assert result.volume_ratio >= fake_volume_config.surge_ratio

    def test_detect_volume_price_divergence(self, fake_volume_config, sample_volume_price_divergence_data):
        """
        测试量价背离检测（量跌价跳）。

        输入:
            - 成交量降至 50% 以下
            - 赔率变化 > 10%

        预期输出 (threat_model_v3):
            - is_anomaly = True
            - anomaly_type = VOLUME_PRICE_DIVERGENCE
        """
        detector = VolumeDetector(fake_volume_config)
        result = detector.detect(sample_volume_price_divergence_data)

        assert result.is_anomaly is True
        assert result.anomaly_type == AnomalyType.VOLUME_PRICE_DIVERGENCE
        assert result.detection_status == DetectionStatus.OK
        assert result.volume_ratio <= (1 / fake_volume_config.surge_ratio)

    def test_detect_insufficient_data(self, fake_volume_config, sample_insufficient_data):
        """
        测试数据不足时的行为。
        """
        detector = VolumeDetector(fake_volume_config)
        result = detector.detect(sample_insufficient_data)

        assert result.detection_status == DetectionStatus.INSUFFICIENT_DATA

    def test_name_property(self, fake_volume_config):
        """
        测试 name 属性。
        """
        detector = VolumeDetector(fake_volume_config)
        assert detector.name == "VolumeDetector"
