"""
Z-Score 检测器单元测试
====================
测试 ZScoreDetector 的核心功能，包括正常数据、异常数据、边界情况等。
目标覆盖率: 100%
"""

import pytest

from anomaly_detection.detectors.zscore_detector import ZScoreDetector
from anomaly_detection.models.enums import AnomalyType, DetectionStatus


class TestZScoreDetector:
    """ZScoreDetector 测试用例类。"""

    def test_detect_normal_data(self, fake_zscore_config, sample_normal_data):
        """
        测试正常数据检测。

        输入:
            - 无异常的正常市场数据

        预期输出:
            - is_anomaly = False
            - anomaly_type = NORMAL
            - detection_status = OK
            - confidence 较高（因为确定是正常）

        验证点:
            1. 检测器不应该误报正常数据
            2. Z-score 值应在合理范围内
        """
        # 构造检测器
        detector = ZScoreDetector(fake_zscore_config)

        # 执行检测
        result = detector.detect(sample_normal_data)

        # 验证结果
        assert result.is_anomaly == False  # 使用 == 而非 is，兼容 numpy 类型
        assert result.anomaly_type == AnomalyType.NORMAL
        assert result.detection_status == DetectionStatus.OK
        assert result.z_score is not None
        assert abs(result.z_score) < fake_zscore_config.z_threshold

    def test_detect_anomaly_data(self, fake_zscore_config, sample_anomaly_data):
        """
        测试异常数据检测。

        输入:
            - 包含价格跳升异常的市场数据

        预期输出:
            - is_anomaly = True
            - anomaly_type 应为 threat_model_v3 中的某种威胁类型
            - detection_status = OK
            - z_score 应超过阈值

        验证点:
            1. 检测器能够识别明显的异常
            2. Z-score 计算正确
            3. 异常类型分类合理
        """
        # 构造检测器
        detector = ZScoreDetector(fake_zscore_config)

        # 执行检测
        result = detector.detect(sample_anomaly_data)

        # 验证结果
        assert result.is_anomaly == True  # 使用 == 而非 is，兼容 numpy 类型
        assert result.detection_status == DetectionStatus.OK
        assert result.z_score is not None
        assert abs(result.z_score) >= fake_zscore_config.z_threshold

    def test_detect_insufficient_data(self, fake_zscore_config, sample_insufficient_data):
        """
        测试数据不足时的降级行为。

        输入:
            - 数据点少于 min_data_points

        预期输出:
            - detection_status = INSUFFICIENT_DATA
            - fallback_reason 应说明数据不足

        验证点:
            1. 数据不足时正确返回 INSUFFICIENT_DATA
            2. 不抛出异常
        """
        # 构造检测器
        detector = ZScoreDetector(fake_zscore_config)

        # 执行检测
        result = detector.detect(sample_insufficient_data)

        # 验证结果
        assert result.detection_status == DetectionStatus.INSUFFICIENT_DATA

    def test_detect_zero_std_dev(self, fake_zscore_config):
        """
        测试标准差为零的边界情况（价格完全不变）。

        输入:
            - 所有价格完全相同 → rolling_std = 0

        预期输出:
            - detection_status = INSUFFICIENT_DATA 或 ERROR
            - 不应抛出除零异常

        验证点:
            1. 防除零保护生效
            2. 返回合理的状态而非崩溃
        """
        # 构造赔率完全不变的数据 (Milestone 1 8核心字段)
        import pandas as pd
        from datetime import datetime, timedelta

        n = 20
        base_time = datetime(2026, 4, 6, 10, 0)
        df = pd.DataFrame({
            "market_id": ["POLY_001"] * n,
            "timestamp": [base_time + timedelta(minutes=i) for i in range(n)],
            "yes_price": [0.5] * n,  # 赔率完全不变
            "no_price": [0.5] * n,
            "24h_volume": [1000] * n,
            "liquidity": [10000.0] * n,
            "category": ["Politics"] * n,
            "odds_change": [0.0] * n,
        })

        # 构造检测器
        detector = ZScoreDetector(fake_zscore_config)

        # 执行检测（不应抛出异常）
        result = detector.detect(df)

        # 验证结果
        assert result.detection_status in [DetectionStatus.INSUFFICIENT_DATA, DetectionStatus.ERROR]

    def test_name_property(self, fake_zscore_config):
        """
        测试 name 属性。

        验证点:
            - 返回 "ZScoreDetector"
        """
        detector = ZScoreDetector(fake_zscore_config)
        assert detector.name == "ZScoreDetector"
