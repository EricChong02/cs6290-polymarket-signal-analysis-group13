"""
数据IO单元测试
==============
测试数据加载器和写入器的功能。
目标覆盖率: 100%
"""

import pytest
import pandas as pd
from pathlib import Path
from datetime import datetime

from anomaly_detection.config.data_impl import CsvParquetDataLoader, CsvParquetDataWriter
from anomaly_detection.models.result import DetectionResult
from anomaly_detection.models.enums import AnomalyType, DetectionStatus


class TestDataLoader:
    """CsvParquetDataLoader 测试用例类。"""

    def test_validate_schema_valid(self, sample_normal_data):
        """测试正常schema验证。"""
        loader = CsvParquetDataLoader()
        assert loader.validate_schema(sample_normal_data) is True

    def test_validate_schema_missing_columns(self):
        """测试缺少必需列时的schema验证。"""
        loader = CsvParquetDataLoader()
        # 创建缺少必需列的DataFrame (缺少 Milestone 1 核心字段)
        df = pd.DataFrame({
            "market_id": ["POLY_001"],
            "timestamp": [datetime.now()],
            "yes_price": [0.5],
            # 缺少 no_price, 24h_volume, liquidity, category, odds_change
        })
        assert loader.validate_schema(df) is False

    def test_load_csv(self, tmp_path, sample_normal_data):
        """测试CSV文件加载。"""
        loader = CsvParquetDataLoader()
        csv_path = tmp_path / "test.csv"
        sample_normal_data.to_csv(csv_path, index=False)

        loaded_df = loader.load(csv_path)
        assert len(loaded_df) == len(sample_normal_data)
        assert list(loaded_df.columns) == list(sample_normal_data.columns)

    def test_load_parquet(self, tmp_path, sample_normal_data):
        """测试Parquet文件加载。"""
        loader = CsvParquetDataLoader()
        parquet_path = tmp_path / "test.parquet"
        sample_normal_data.to_parquet(parquet_path, index=False)

        loaded_df = loader.load(parquet_path)
        assert len(loaded_df) == len(sample_normal_data)
        assert list(loaded_df.columns) == list(sample_normal_data.columns)

    def test_load_directory(self, tmp_path, sample_normal_data):
        """测试目录加载。"""
        loader = CsvParquetDataLoader()
        # 创建两个测试文件
        df1 = sample_normal_data.iloc[:10].copy()
        df2 = sample_normal_data.iloc[10:].copy()

        df1.to_csv(tmp_path / "file1.csv", index=False)
        df2.to_csv(tmp_path / "file2.csv", index=False)

        loaded_df = loader.load_directory(tmp_path)
        assert len(loaded_df) == len(sample_normal_data)


class TestDataWriter:
    """CsvParquetDataWriter 测试用例类。"""

    def _create_test_results(self):
        """创建测试用的检测结果列表。"""
        return [
            DetectionResult(
                market_id="POLY_001",
                timestamp=datetime.now(),
                is_anomaly=True,
                anomaly_type=AnomalyType.WASH_TRADING,
                confidence=0.85,
                z_score=3.2,
                detection_status=DetectionStatus.OK
            ),
            DetectionResult(
                market_id="POLY_002",
                timestamp=datetime.now(),
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.9,
                detection_status=DetectionStatus.OK
            )
        ]

    def test_write_results_csv(self, tmp_path):
        """测试CSV格式结果写入。"""
        writer = CsvParquetDataWriter()
        results = self._create_test_results()
        output_dir = tmp_path / "output"

        output_path = writer.write_results(results, output_dir, fmt="csv")

        assert output_path.exists()
        assert output_path.suffix == ".csv"

        # 验证文件内容
        df = pd.read_csv(output_path)
        assert len(df) == 2
        assert "market_id" in df.columns
        assert "is_anomaly" in df.columns
        assert "confidence" in df.columns

    def test_write_results_parquet(self, tmp_path):
        """测试Parquet格式结果写入。"""
        writer = CsvParquetDataWriter()
        results = self._create_test_results()
        output_dir = tmp_path / "output"

        output_path = writer.write_results(results, output_dir, fmt="parquet")

        assert output_path.exists()
        assert output_path.suffix == ".parquet"

        # 验证文件内容
        df = pd.read_parquet(output_path)
        assert len(df) == 2

    def test_write_report(self, tmp_path):
        """测试验证报告写入。"""
        writer = CsvParquetDataWriter()
        report_data = {
            "overall_metrics": {
                "tpr": 0.85,
                "fpr": 0.05,
                "f1_score": 0.87
            },
            "config": {"window_size": 30, "z_threshold": 2.5}
        }
        output_dir = tmp_path / "report"

        output_path = writer.write_report(report_data, output_dir)

        assert output_path.exists()
        assert output_path.suffix == ".json"

        # 验证文件内容
        import json
        with open(output_path, "r", encoding="utf-8") as f:
            loaded_report = json.load(f)
        assert loaded_report["overall_metrics"]["tpr"] == 0.85

    def test_generate_filename(self):
        """测试输出文件名生成。"""
        writer = CsvParquetDataWriter()
        results = self._create_test_results()

        filename = writer._generate_filename(results, "parquet")
        assert "detection_results_" in filename
        assert "_multi" in filename  # 多个市场
        assert filename.endswith(".parquet")

        # 单个市场的情况
        single_result = [results[0]]
        filename_single = writer._generate_filename(single_result, "csv")
        assert "_POLY_001" in filename_single
        assert filename_single.endswith(".csv")

    # ========== Negative Tests: Exception and Error Handling ==========

    def test_load_file_not_found(self):
        """测试加载不存在的文件抛出 FileNotFoundError。"""
        loader = CsvParquetDataLoader()
        non_existent_path = Path("/tmp/non_existent_file.csv")

        with pytest.raises(FileNotFoundError):
            loader.load(non_existent_path)

    def test_load_unsupported_extension(self, tmp_path):
        """测试加载不支持的文件扩展名抛出 ValueError。"""
        loader = CsvParquetDataLoader()
        unsupported_path = tmp_path / "test.json"
        unsupported_path.write_text("{}")

        with pytest.raises(ValueError, match="Unsupported file format"):
            loader.load(unsupported_path)

    def test_load_corrupted_parquet(self, tmp_path):
        """测试加载损坏的 Parquet 文件抛出异常。"""
        loader = CsvParquetDataLoader()
        corrupted_path = tmp_path / "corrupted.parquet"
        # 写入无效的 Parquet 数据
        corrupted_path.write_bytes(b"INVALID_PARquet_DATA")

        with pytest.raises(Exception):  # ArrowInvalid 或类似异常
            loader.load(corrupted_path)

    def test_load_empty_directory_returns_empty_df(self, tmp_path):
        """测试加载空目录返回空 DataFrame（不抛异常）。"""
        loader = CsvParquetDataLoader()
        empty_dir = tmp_path / "empty_dir"
        empty_dir.mkdir()

        result = loader.load_directory(empty_dir)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    def test_load_directory_no_valid_files_returns_empty_df(self, tmp_path):
        """测试加载只有无效文件的目录返回空 DataFrame（不抛异常）。"""
        loader = CsvParquetDataLoader()
        # 创建不支持的文件类型
        (tmp_path / "invalid1.txt").write_text("invalid")
        (tmp_path / "invalid2.json").write_text("{}")

        result = loader.load_directory(tmp_path)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    def test_write_results_empty_list_returns_path(self, tmp_path):
        """测试写入空检测结果列表返回路径（不抛异常）。"""
        writer = CsvParquetDataWriter()
        empty_results = []
        output_dir = tmp_path / "output"

        result = writer.write_results(empty_results, output_dir, fmt="csv")
        # 实现不抛异常，直接返回 output_path
        assert result == output_dir

    def test_write_results_unsupported_format(self, tmp_path):
        """测试写入不支持的格式抛出 ValueError。"""
        writer = CsvParquetDataWriter()
        results = [
            DetectionResult(
                market_id="POLY_001",
                timestamp=datetime.now(),
                is_anomaly=True,
                anomaly_type=AnomalyType.WASH_TRADING,
                confidence=0.85,
                detection_status=DetectionStatus.OK
            )
        ]
        output_dir = tmp_path / "output"

        with pytest.raises(ValueError, match="Unsupported output format"):
            writer.write_results(results, output_dir, fmt="json")
