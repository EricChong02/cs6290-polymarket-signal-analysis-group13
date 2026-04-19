"""
对外API单元测试
===============
测试 api.py 中的对外接口函数。
目标覆盖率: 100%
"""

import pytest
import pandas as pd
from pathlib import Path

from anomaly_detection.api import create_detector_container, detect_anomalies, run_pipeline_once
from anomaly_detection.interfaces.container import DetectorContainer


class TestAPI:
    """API 测试用例类。"""

    def test_create_detector_container(self):
        """测试容器创建函数。"""
        # 使用内置默认配置创建容器
        container = create_detector_container()
        assert isinstance(container, DetectorContainer)
        assert container.primary_detector is not None
        assert container.secondary_detector is not None
        assert container.fallback_detector is not None

    def test_detect_anomalies(self, sample_normal_data):
        """测试单次异常检测API。"""
        results = detect_anomalies(sample_normal_data)
        assert isinstance(results, list)
        assert len(results) >= 1
        assert hasattr(results[0], 'is_anomaly')
        assert hasattr(results[0], 'confidence')

    def test_detect_anomalies_with_existing_container(self, test_container, sample_normal_data):
        """测试使用已有的容器进行检测。"""
        results = detect_anomalies(sample_normal_data, container=test_container)
        assert isinstance(results, list)
        assert len(results) >= 1

    def test_run_pipeline_once(self, tmp_path, sample_normal_data):
        """测试单次运行Pipeline API。"""
        # 先创建测试输入文件
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        input_file = input_dir / "test_data.csv"
        sample_normal_data.to_csv(input_file, index=False)

        # 创建临时配置文件
        config_content = """
pipeline:
  data_input_dir: "{input_dir}"
  data_output_dir: "{output_dir}"
  report_output_dir: "{report_dir}"
        """.format(
            input_dir=str(input_dir),
            output_dir=str(tmp_path / "output"),
            report_dir=str(tmp_path / "report")
        )
        config_file = tmp_path / "detector.yaml"
        config_file.write_text(config_content)

        # 运行一次pipeline
        results = run_pipeline_once(input_path=input_file, config_path=str(config_file))
        assert isinstance(results, list)
        assert len(results) >= 1

        # 验证输出文件存在
        output_dir = tmp_path / "output"
        assert any(output_dir.iterdir())  # 目录下有文件
