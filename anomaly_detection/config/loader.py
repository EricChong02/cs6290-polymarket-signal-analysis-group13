"""
配置加载器
=========
从 YAML 文件加载配置，提供各配置接口的具体实现。
"""

import logging
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from anomaly_detection.interfaces.config import (
    IFusionConfig,
    IPipelineConfig,
    IThresholdConfig,
    IVolumeConfig,
    IZScoreConfig,
)

logger = logging.getLogger(__name__)


class YamlConfigLoader:
    """
    YAML 配置加载器。

    描述:
        从 detector.yaml 和 threshold_rules.yaml 加载配置，
        提供各配置接口的具体实现类。

    核心方法:
        load_detector_config() - 加载检测器配置
        load_threshold_rules() - 加载阈值规则
    """

    def __init__(self, config_dir: Path):
        self._config_dir = config_dir

    def load_zscore_config(self) -> IZScoreConfig:
        """
        加载 Z-Score 配置。

        输出:
            IZScoreConfig - Z-Score 配置实现

        功能:
            1. 从 detector.yaml 读取 zscore 段
            2. 返回 ZScoreConfigImpl 实例

        注意事项:
            - 字段缺失时使用默认值
            - 默认值: window_size=30, z_threshold=2.5, min_data_points=10
        """
        config = self._load_yaml("detector.yaml")
        zscore_config = config.get("zscore", {})
        return ZScoreConfigImpl(
            window_size=zscore_config.get("window_size", 30),
            z_threshold=zscore_config.get("z_threshold", 2.5),
            min_data_points=zscore_config.get("min_data_points", 10),
        )

    def load_volume_config(self) -> IVolumeConfig:
        """
        加载 Volume 配置。

        输出:
            IVolumeConfig - Volume 配置实现

        默认值:
            surge_ratio=2.0, lookback_minutes=10
        """
        config = self._load_yaml("detector.yaml")
        volume_config = config.get("volume", {})
        return VolumeConfigImpl(
            surge_ratio=volume_config.get("surge_ratio", 2.0),
            lookback_minutes=volume_config.get("lookback_minutes", 10),
        )

    def load_threshold_config(self) -> IThresholdConfig:
        """
        加载 Threshold 配置。

        输出:
            IThresholdConfig - Threshold 配置实现

        功能:
            1. 从 detector.yaml 读取 threshold 段获取 rules_path
            2. 从 threshold_rules.yaml 加载规则列表
            3. 返回 ThresholdConfigImpl 实例
        """
        config = self._load_yaml("detector.yaml")
        threshold_config = config.get("threshold", {})
        rules_path = threshold_config.get("rules_path", "config/threshold_rules.yaml")
        rules_config = self._load_yaml(Path(rules_path).name)
        rules = rules_config.get("threshold_rules", [])
        return ThresholdConfigImpl(rules=rules)

    def load_fusion_config(self) -> IFusionConfig:
        """
        加载 Fusion 配置。

        输出:
            IFusionConfig - Fusion 配置实现

        默认值:
            min_confidence=0.6, conflict_weight_z=0.65, conflict_weight_v=0.35
        """
        config = self._load_yaml("detector.yaml")
        fusion_config = config.get("fusion", {})
        return FusionConfigImpl(
            min_confidence=fusion_config.get("min_confidence", 0.6),
            conflict_weight_z=fusion_config.get("conflict_weight_z", 0.65),
            conflict_weight_v=fusion_config.get("conflict_weight_v", 0.35),
        )

    def load_pipeline_config(self) -> IPipelineConfig:
        """
        加载 Pipeline 配置。

        输出:
            IPipelineConfig - Pipeline 配置实现

        默认值:
            watch_interval_sec=60, output_format="parquet", max_retry=3
        """
        config = self._load_yaml("detector.yaml")
        pipeline_config = config.get("pipeline", {})
        return PipelineConfigImpl(
            watch_interval_sec=pipeline_config.get("watch_interval_sec", 60),
            output_format=pipeline_config.get("output_format", "parquet"),
            max_retry=pipeline_config.get("max_retry", 3),
            data_input_dir=pipeline_config.get("data_input_dir", "data/input"),
            data_output_dir=pipeline_config.get("data_output_dir", "data/output"),
            report_output_dir=pipeline_config.get("report_output_dir", "data/report"),
        )

    def _load_yaml(self, filename: str) -> Dict[str, Any]:
        """
        加载 YAML 文件。

        输入:
            filename (str) - 文件名

        输出:
            Dict[str, Any] - 解析后的配置字典

        注意事项:
            - 文件不存在时返回空字典
            - 解析失败时记录错误并返回空字典
        """
        file_path = self._config_dir / filename
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except FileNotFoundError:
            logger.warning(f"Config file not found: {file_path}, using defaults")
            return {}
        except yaml.YAMLError as e:
            logger.error(f"Failed to parse YAML file {file_path}: {e}")
            return {}


# ============= 配置接口实现类 =============


class ZScoreConfigImpl(IZScoreConfig):
    """Z-Score 配置实现类。"""

    def __init__(self, window_size: int = 30, z_threshold: float = 2.5, min_data_points: int = 10):
        self._window_size = window_size
        self._z_threshold = z_threshold
        self._min_data_points = min_data_points

    @property
    def window_size(self) -> int:
        return self._window_size

    @property
    def z_threshold(self) -> float:
        return self._z_threshold

    @property
    def min_data_points(self) -> int:
        return self._min_data_points


class VolumeConfigImpl(IVolumeConfig):
    """Volume 配置实现类。"""

    def __init__(self, surge_ratio: float = 2.0, lookback_minutes: int = 10):
        self._surge_ratio = surge_ratio
        self._lookback_minutes = lookback_minutes

    @property
    def surge_ratio(self) -> float:
        return self._surge_ratio

    @property
    def lookback_minutes(self) -> int:
        return self._lookback_minutes


class ThresholdConfigImpl(IThresholdConfig):
    """Threshold 配置实现类。"""

    DEFAULT_RULES = [
        {
            "threat_type": "wash_trading",
            "conditions": {
                "volume_surge_ratio": 3.0,   # 10min成交量增幅≥200% (ratio≥3.0)
                "price_change_max": 0.05,     # 赔率变动≤±5%
            },
            "anomaly_type": "wash_trading",
        },
        {
            "threat_type": "volume_price_divergence",
            "conditions": {
                "volume_drop_ratio": 0.2,     # 量缩≥80%
                "price_change_min": 0.10,     # 赔率涨≥10%
            },
            "anomaly_type": "volume_price_divergence",
        },
        {
            "threat_type": "odds_manipulation",
            "conditions": {
                "volume_surge_ratio": 2.5,    # 成交量增≥150%
                "price_change_min": 0.20,     # 5min赔率变动≥±20%
            },
            "anomaly_type": "odds_manipulation",
        },
        {
            "threat_type": "unilateral_liquidity",
            "conditions": {
                "liquidity_max": 100.0,       # 低流动性环境
                "price_change_min": 0.15,     # 赔率变动≥±15%
            },
            "anomaly_type": "unilateral_liquidity",
        },
    ]

    def __init__(self, rules: Optional[list] = None):
        self._rules = rules if rules is not None else self.DEFAULT_RULES

    @property
    def rules(self) -> list:
        return self._rules


class FusionConfigImpl(IFusionConfig):
    """Fusion 配置实现类。"""

    def __init__(
        self,
        min_confidence: float = 0.6,
        conflict_weight_z: float = 0.65,
        conflict_weight_v: float = 0.35,
    ):
        self._min_confidence = min_confidence
        self._conflict_weight_z = conflict_weight_z
        self._conflict_weight_v = conflict_weight_v

    @property
    def min_confidence(self) -> float:
        return self._min_confidence

    @property
    def conflict_weight_z(self) -> float:
        return self._conflict_weight_z

    @property
    def conflict_weight_v(self) -> float:
        return self._conflict_weight_v


class PipelineConfigImpl(IPipelineConfig):
    """Pipeline 配置实现类。"""

    def __init__(
        self,
        watch_interval_sec: int = 60,
        output_format: str = "parquet",
        max_retry: int = 3,
        data_input_dir: str = "data/input",
        data_output_dir: str = "data/output",
        report_output_dir: str = "data/report",
    ):
        self._watch_interval_sec = watch_interval_sec
        self._output_format = output_format
        self._max_retry = max_retry
        self._data_input_dir = data_input_dir
        self._data_output_dir = data_output_dir
        self._report_output_dir = report_output_dir

    @property
    def watch_interval_sec(self) -> int:
        return self._watch_interval_sec

    @property
    def output_format(self) -> str:
        return self._output_format

    @property
    def max_retry(self) -> int:
        return self._max_retry

    @property
    def data_input_dir(self) -> str:
        return self._data_input_dir

    @property
    def data_output_dir(self) -> str:
        return self._data_output_dir

    @property
    def report_output_dir(self) -> str:
        return self._report_output_dir
