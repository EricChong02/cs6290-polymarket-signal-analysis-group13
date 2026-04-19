"""
测试配置和公共 fixtures
========================
提供所有测试用例共享的 fixtures 和配置。
所有测试数据遵循 Milestone 1 标准化数据模型（8核心字段）。
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

from anomaly_detection.config.loader import ZScoreConfigImpl, VolumeConfigImpl, ThresholdConfigImpl, FusionConfigImpl, PipelineConfigImpl
from anomaly_detection.interfaces.container import DetectorContainer
from anomaly_detection.config.data_impl import CsvParquetDataLoader, CsvParquetDataWriter


@pytest.fixture
def fake_zscore_config():
    """提供测试用的 Z-Score 配置。"""
    return ZScoreConfigImpl(
        window_size=10,
        z_threshold=2.5,
        min_data_points=5,
    )


@pytest.fixture
def fake_volume_config():
    """提供测试用的 Volume 配置。"""
    return VolumeConfigImpl(
        surge_ratio=2.0,
        lookback_minutes=5,
    )


@pytest.fixture
def fake_threshold_config():
    """提供测试用的 Threshold 配置 (基于 threat_model_v3)。"""
    rules = [
        {
            "threat_type": "wash_trading",
            "conditions": {
                "volume_surge_ratio": 3.0,
                "price_change_max": 0.05,
            },
            "anomaly_type": "wash_trading",
        },
        {
            "threat_type": "volume_price_divergence",
            "conditions": {
                "volume_drop_ratio": 0.2,
                "price_change_min": 0.10,
            },
            "anomaly_type": "volume_price_divergence",
        },
        {
            "threat_type": "odds_manipulation",
            "conditions": {
                "volume_surge_ratio": 2.5,
                "price_change_min": 0.20,
            },
            "anomaly_type": "odds_manipulation",
        },
    ]
    return ThresholdConfigImpl(rules=rules)


@pytest.fixture
def fake_fusion_config():
    """提供测试用的 Fusion 配置。"""
    return FusionConfigImpl(
        min_confidence=0.6,
        conflict_weight_z=0.65,
        conflict_weight_v=0.35,
    )


@pytest.fixture
def fake_pipeline_config(tmp_path):
    """提供测试用的 Pipeline 配置。"""
    return PipelineConfigImpl(
        watch_interval_sec=10,
        output_format="csv",
        max_retry=3,
        data_input_dir=str(tmp_path / "input"),
        data_output_dir=str(tmp_path / "output"),
        report_output_dir=str(tmp_path / "report"),
    )


def _make_milestone1_df(n, market_id, base_time, yes_prices, volumes, liquidity=10000.0):
    """
    构建符合 Milestone 1 标准化数据模型的 DataFrame。
    8核心字段: market_id, timestamp, yes_price, no_price, 24h_volume,
              liquidity, category, odds_change
    """
    no_prices = [1.0 - yp for yp in yes_prices]
    odds_changes = [0.0] + [
        (yes_prices[i] - yes_prices[i-1]) / yes_prices[i-1] * 100 if yes_prices[i-1] != 0 else 0.0
        for i in range(1, n)
    ]
    return pd.DataFrame({
        "market_id": [market_id] * n,
        "timestamp": [base_time + timedelta(minutes=i) for i in range(n)],
        "yes_price": yes_prices,
        "no_price": no_prices,
        "24h_volume": volumes,
        "liquidity": [liquidity] * n,
        "category": ["Politics"] * n,
        "odds_change": odds_changes,
    })


@pytest.fixture
def sample_normal_data():
    """提供正常的测试数据，无异常。符合 Milestone 1 8核心字段。"""
    n = 20
    base_time = datetime(2026, 4, 6, 10, 0)
    yes_prices = [0.5 + 0.01 * (i % 5) for i in range(n)]
    volumes = [1000 + 100 * (i % 3) for i in range(n)]
    return _make_milestone1_df(n, "POLY_001", base_time, yes_prices, volumes)


@pytest.fixture
def sample_anomaly_data():
    """包含赔率跳升异常的测试数据。符合 Milestone 1。"""
    n = 20
    base_time = datetime(2026, 4, 6, 10, 0)
    yes_prices = [0.5 + 0.01 * (i % 5) for i in range(15)] + [0.7, 0.72, 0.75, 0.74, 0.76]
    volumes = [1000 + 100 * (i % 3) for i in range(n)]
    return _make_milestone1_df(n, "POLY_001", base_time, yes_prices, volumes)


@pytest.fixture
def sample_wash_trading_data():
    """包含洗盘交易异常的数据：量增价稳。符合 Milestone 1。

    关键：最后一点的成交量要 >= lookback_minutes(5) 内均值的 2 倍
    threat_model_v3: 10min成交量增幅≥200%、赔率变动≤±5%
    """
    n = 20
    base_time = datetime(2026, 4, 6, 10, 0)
    yes_prices = [0.50 + 0.005 * ((-1) ** i) for i in range(n)]
    # 最后一分钟成交量激增到5000，使ratio≥3.0 (5000/1400=3.57)
    volumes = [1000] * 19 + [5000]
    return _make_milestone1_df(n, "POLY_001", base_time, yes_prices, volumes)


@pytest.fixture
def sample_volume_price_divergence_data():
    """包含量价背离异常的数据：量跌价跳。符合 Milestone 1。

    threat_model_v3: 量缩≥80%且赔率涨≥10%
    """
    n = 20
    base_time = datetime(2026, 4, 6, 10, 0)
    yes_prices = [0.50] * 16 + [0.55, 0.57, 0.58, 0.60]
    # 最后一分钟成交量降至100，使ratio≤0.2 (100/910=0.11)
    volumes = [1000] * 19 + [100]
    return _make_milestone1_df(n, "POLY_001", base_time, yes_prices, volumes)


# Backward-compatible alias
@pytest.fixture
def sample_informed_trading_data(sample_volume_price_divergence_data):
    """Alias for sample_volume_price_divergence_data (legacy name)."""
    return sample_volume_price_divergence_data


@pytest.fixture
def sample_insufficient_data():
    """数据点不足的测试数据。符合 Milestone 1。"""
    n = 3
    base_time = datetime(2026, 4, 6, 10, 0)
    yes_prices = [0.5, 0.51, 0.52]
    volumes = [1000, 1100, 1200]
    return _make_milestone1_df(n, "POLY_001", base_time, yes_prices, volumes)


@pytest.fixture
def test_container(fake_zscore_config, fake_volume_config, fake_threshold_config, fake_fusion_config, fake_pipeline_config):
    """提供测试用的依赖注入容器。"""
    data_loader = CsvParquetDataLoader()
    data_writer = CsvParquetDataWriter()

    container = DetectorContainer(
        zscore_config=fake_zscore_config,
        volume_config=fake_volume_config,
        threshold_config=fake_threshold_config,
        fusion_config=fake_fusion_config,
        pipeline_config=fake_pipeline_config,
        data_loader=data_loader,
        data_writer=data_writer,
    )

    return container
