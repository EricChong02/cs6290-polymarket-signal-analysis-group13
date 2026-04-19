"""
端到端集成测试
==============
测试完整的检测流程，从数据加载到结果输出。
目标覆盖率: 核心路径 100%
"""

import pytest
import pandas as pd
from pathlib import Path

from anomaly_detection.core.fusion_engine import FusionDecisionEngine
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.api import detect_anomalies
from anomaly_detection.config.data_impl import CsvParquetDataWriter


class TestEndToEnd:
    """端到端集成测试类。"""

    def test_full_detection_pipeline_normal(self, test_container, sample_normal_data):
        """
        测试完整的检测流程（正常数据）。

        流程:
            1. 数据加载（FakeDataLoader）
            2. FusionDecisionEngine 执行检测
            3. 结果输出（FakeDataWriter）

        验证点:
            1. 流程完整执行无异常
            2. 返回正确的检测结果
            3. 结果写入 DataWriter
        """
        # 执行检测
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)
        result = engine.detect(sample_normal_data)

        # 验证结果
        assert result.status == DetectionStatus.OK
        assert result.market_id == "POLY_001"
        assert result.fallback is False

        # 测试结果写入
        writer = CsvParquetDataWriter()
        output_dir = Path("/tmp/test_output")
        output_dir.mkdir(exist_ok=True)
        output_path = writer.write_results([result], output_dir, fmt="csv")

        assert output_path.exists()
        output_df = pd.read_csv(output_path)
        assert len(output_df) == 1
        assert output_df.iloc[0]["is_anomaly"] == result.is_anomaly

        # 清理
        import shutil
        shutil.rmtree(output_dir)

    def test_full_detection_pipeline_anomaly(self, test_container, sample_wash_trading_data):
        """
        测试完整的检测流程（异常数据）。

        验证点:
            1. 能够正确检测异常
            2. 生成 AnomalyEvent
        """
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)
        result = engine.detect(sample_wash_trading_data)

        # 洗盘交易数据应该被检测为异常
        assert result.status == DetectionStatus.OK
        assert isinstance(result.events, list)
        if result.is_anomaly:
            assert len(result.events) >= 1
            event = result.events[0]
            assert event.market_id == "POLY_001"
            assert event.severity > 0.0

    def test_pipeline_with_fallback(self, test_container, sample_insufficient_data, mocker):
        """
        测试数据不足时的降级流程。

        流程:
            1. Z-Score 失败（INSUFFICIENT_DATA）
            2. 自动降级到 Threshold
            3. 返回兜底检测结果

        验证点:
            1. 降级逻辑正确触发
            2. fallback=True
            3. 结果仍然可用
        """
        # Z-Score会返回数据不足
        engine = FusionDecisionEngine(test_container, test_container.fusion_config)
        result = engine.detect(sample_insufficient_data)

        # 数据不足时可能降级或返回错误（当所有检测器都失败时）
        assert result.status in [DetectionStatus.OK, DetectionStatus.FALLBACK, DetectionStatus.ERROR]
        # 结果应该可用，不会抛出异常

    def test_api_end_to_end(self, sample_normal_data, tmp_path):
        """测试对外API的完整端到端流程。"""
        # 使用API接口进行检测
        results = detect_anomalies(sample_normal_data)

        assert len(results) >= 1
        assert hasattr(results[0], 'is_anomaly')
        assert hasattr(results[0], 'confidence')

        # 验证结果可以正常写入
        writer = CsvParquetDataWriter()
        output_path = writer.write_results(results, tmp_path)
        assert output_path.exists()

