"""
依赖注入容器
============
管理所有检测器实例和配置的依赖注入容器。
支持测试时注入 Mock/Fake 依赖，实现完全隔离的单元测试。
"""

from anomaly_detection.interfaces.config import (
    IFusionConfig,
    IPipelineConfig,
    IThresholdConfig,
    IVolumeConfig,
    IZScoreConfig,
)
from anomaly_detection.interfaces.data import IDataLoader, IDataWriter
from anomaly_detection.interfaces.detector import IDetector


class DetectorContainer:
    """
    依赖注入容器，管理所有检测器实例和外部依赖。

    描述:
        集中管理异常检测模块的所有组件依赖关系。
        生产环境中从 YAML 配置文件构建真实实例；
        测试环境中注入 Fake/Mock 实现，实现完全隔离。

    属性:
        zscore_config    (IZScoreConfig)    - Z-Score 检测器配置
        volume_config    (IVolumeConfig)    - 成交量检测器配置
        threshold_config (IThresholdConfig) - 阈值兜底检测器配置
        fusion_config    (IFusionConfig)    - 融合决策引擎配置
        pipeline_config  (IPipelineConfig)  - 联动调度层配置
        data_loader      (IDataLoader)      - 数据加载器实例
        data_writer      (IDataWriter)      - 数据写入器实例
        primary_detector   (IDetector)      - 主检测器（ZScoreDetector）
        secondary_detector (IDetector)      - 辅助检测器（VolumeDetector）
        fallback_detector  (IDetector)      - 兜底检测器（ThresholdDetector）

    方法:
        from_yaml(config_path) -> DetectorContainer  [类方法]
            从 YAML 配置文件构建容器，用于生产环境。

        register_detector(role, detector) -> None
            注册/替换指定角色的检测器实例。

    注意事项:
        - 所有依赖通过构造函数或 register 方法注入，不在内部 new 实例
        - from_yaml() 是生产环境的标准构建方式
        - 测试时直接构造 DetectorContainer 并传入 Fake/Mock 对象
    """

    def __init__(
        self,
        zscore_config: IZScoreConfig,
        volume_config: IVolumeConfig,
        threshold_config: IThresholdConfig,
        fusion_config: IFusionConfig,
        pipeline_config: IPipelineConfig,
        data_loader: IDataLoader,
        data_writer: IDataWriter,
    ):
        """
        输入:
            zscore_config    - Z-Score 检测器配置实例
            volume_config    - 成交量检测器配置实例
            threshold_config - 阈值兜底检测器配置实例
            fusion_config    - 融合决策引擎配置实例
            pipeline_config  - 联动调度层配置实例
            data_loader      - 数据加载器实例
            data_writer      - 数据写入器实例

        功能:
            1. 保存所有配置和数据依赖
            2. 根据配置创建三类检测器实例（primary / secondary / fallback）
            3. 将检测器实例注册到容器中

        注意事项:
            - 构造时即创建检测器实例，确保启动时配置校验完成
            - 检测器创建失败应抛出明确异常，不静默忽略
        """
        self.zscore_config = zscore_config
        self.volume_config = volume_config
        self.threshold_config = threshold_config
        self.fusion_config = fusion_config
        self.pipeline_config = pipeline_config
        self.data_loader = data_loader
        self.data_writer = data_writer

        self.primary_detector: IDetector = None      # 由 _build_detectors() 填充
        self.secondary_detector: IDetector = None
        self.fallback_detector: IDetector = None

        # 构建检测器实例
        self._build_detectors()

    def _build_detectors(self) -> None:
        """
        构建三类检测器实例。
        """
        from anomaly_detection.detectors.zscore_detector import ZScoreDetector
        from anomaly_detection.detectors.volume_detector import VolumeDetector
        from anomaly_detection.detectors.threshold_detector import ThresholdDetector

        self.primary_detector = ZScoreDetector(self.zscore_config)
        self.secondary_detector = VolumeDetector(self.volume_config)
        self.fallback_detector = ThresholdDetector(self.threshold_config)

    @classmethod
    def from_yaml(cls, config_path: str) -> "DetectorContainer":
        """
        从 YAML 配置文件构建依赖注入容器。

        输入:
            config_path (str) - detector.yaml 配置文件路径

        输出:
            DetectorContainer - 完整初始化的容器实例

        功能:
            1. 读取并解析 detector.yaml 和 threshold_rules.yaml
            2. 构建各配置接口的实现类实例
            3. 构建 DataLoader 和 DataWriter 实例
            4. 创建三类检测器实例
            5. 返回完整的 DetectorContainer

        注意事项:
            - 配置文件不存在时抛出 FileNotFoundError
            - 配置字段缺失时使用默认值并记录警告
            - threshold_rules.yaml 路径从 detector.yaml 中读取或使用默认相对路径
        """
        from pathlib import Path
        from anomaly_detection.config.loader import YamlConfigLoader
        from anomaly_detection.config.data_impl import CsvParquetDataLoader, CsvParquetDataWriter

        config_path = Path(config_path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        config_dir = config_path.parent
        loader = YamlConfigLoader(config_dir)

        # 加载所有配置
        zscore_config = loader.load_zscore_config()
        volume_config = loader.load_volume_config()
        threshold_config = loader.load_threshold_config()
        fusion_config = loader.load_fusion_config()
        pipeline_config = loader.load_pipeline_config()

        # 构建数据加载器和写入器
        data_loader = CsvParquetDataLoader()
        data_writer = CsvParquetDataWriter()

        # 创建容器
        return cls(
            zscore_config=zscore_config,
            volume_config=volume_config,
            threshold_config=threshold_config,
            fusion_config=fusion_config,
            pipeline_config=pipeline_config,
            data_loader=data_loader,
            data_writer=data_writer,
        )

    def register_detector(self, role: str, detector: IDetector) -> None:
        """
        注册或替换指定角色的检测器。

        输入:
            role     (str)       - 检测器角色: "primary" / "secondary" / "fallback"
            detector (IDetector) - 检测器实例

        功能:
            将指定角色的检测器替换为传入的实例，用于测试时注入 Mock。

        注意事项:
            - role 不合法时抛出 ValueError
        """
        if role == "primary":
            self.primary_detector = detector
        elif role == "secondary":
            self.secondary_detector = detector
        elif role == "fallback":
            self.fallback_detector = detector
        else:
            raise ValueError(f"Invalid detector role: {role}. Must be one of 'primary', 'secondary', 'fallback'")
