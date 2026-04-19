"""
配置接口定义
============
定义各组件所需的配置抽象接口，通过依赖注入实现解耦。
所有配置均从 config/detector.yaml 加载，支持热更新和网格搜索调参。
"""

from abc import ABC, abstractmethod


class IZScoreConfig(ABC):
    """
    Z-Score 检测器配置接口。

    描述:
        为 ZScoreDetector 提供运行时参数，包括滚动窗口大小、异常判定阈值、
        最少数据点数等。实现类从 detector.yaml 的 zscore 段加载。

    属性:
        window_size     (int)   - 滚动窗口大小（分钟），默认 30
        z_threshold     (float) - Z-score 异常判定阈值，默认 2.5
        min_data_points (int)   - 最少数据点数，低于此值触发降级，默认 10

    注意事项:
        - window_size 和 z_threshold 是 ParameterTuner 网格搜索的核心调参目标
        - min_data_points 必须 < window_size，否则永远不会有足够数据
    """

    @property
    @abstractmethod
    def window_size(self) -> int:
        ...

    @property
    @abstractmethod
    def z_threshold(self) -> float:
        ...

    @property
    @abstractmethod
    def min_data_points(self) -> int:
        ...


class IVolumeConfig(ABC):
    """
    成交量检测器配置接口。

    描述:
        为 VolumeDetector 提供运行时参数。阈值来源于成员3号威胁模型 v3.0
        中定义的成交量激增倍数和回溯窗口。

    属性:
        surge_ratio      (float) - 成交量激增倍数阈值，默认 2.0（即200%增长判定为异常）
        lookback_minutes (int)   - 回溯窗口大小（分钟），默认 10

    注意事项:
        - surge_ratio 来自成员3号威胁模型，修改需与3号协商
        - lookback_minutes 应与数据采样频率匹配
    """

    @property
    @abstractmethod
    def surge_ratio(self) -> float:
        ...

    @property
    @abstractmethod
    def lookback_minutes(self) -> int:
        ...


class IThresholdConfig(ABC):
    """
    阈值兜底检测器配置接口。

    描述:
        为 ThresholdDetector 提供多阈值规则配置。规则直接来自成员3号
        威胁模型 v3.0 中定义的可观测信号量化阈值，以 YAML 配置注入，不硬编码。

    属性:
        rules (list[dict]) - 阈值规则列表，每条规则包含:
            - threat_type (str): 威胁类型名称
            - conditions (dict): 触发条件（如 volume_surge_ratio, price_change_max 等）
            - anomaly_type (str): 对应的 AnomalyType 枚举值

    注意事项:
        - 规则从 config/threshold_rules.yaml 加载
        - 成员3号更新威胁模型后直接更新 YAML 文件即可，无需改代码
        - 规则之间可能存在重叠，ThresholdDetector 按优先级顺序匹配第一条命中规则
    """

    @property
    @abstractmethod
    def rules(self) -> list:
        ...


class IFusionConfig(ABC):
    """
    融合决策引擎配置接口。

    描述:
        为 FusionDecisionEngine 和 ConflictResolver 提供融合策略参数，
        包括最低置信度阈值和冲突加权权重。

    属性:
        min_confidence    (float) - 最低置信度阈值，低于此值标注 review_required，默认 0.6
        conflict_weight_z (float) - Z-Score 在冲突加权投票中的权重，默认 0.65
        conflict_weight_v (float) - Volume 在冲突加权投票中的权重，默认 0.35

    注意事项:
        - conflict_weight_z + conflict_weight_v 应等于 1.0
        - min_confidence 过低会导致大量低质量结果流入成员4号
    """

    @property
    @abstractmethod
    def min_confidence(self) -> float:
        ...

    @property
    @abstractmethod
    def conflict_weight_z(self) -> float:
        ...

    @property
    @abstractmethod
    def conflict_weight_v(self) -> float:
        ...


class IPipelineConfig(ABC):
    """
    联动调度层配置接口。

    描述:
        为 PipelineRunner 和 DirectoryWatcher 提供运行时配置，
        包括监控间隔、输出格式、重试次数、输入输出目录路径等。

    属性:
        watch_interval_sec (int) - 目录监控轮询间隔（秒），默认 60，最小 10
        output_format      (str) - 输出文件格式，"csv" 或 "parquet"，默认 "parquet"
        max_retry          (int) - 检测失败最大重试次数，默认 3
        data_input_dir     (str) - 成员1号数据仓库目录路径
        data_output_dir    (str) - 成员4号输入目录路径
        report_output_dir  (str) - 成员3号闭环验证报告输出目录路径

    注意事项:
        - data_input_dir 必须存在且可读
        - data_output_dir 和 report_output_dir 不存在时应自动创建
        - watch_interval_sec 设置过小会增加 I/O 开销
    """

    @property
    @abstractmethod
    def watch_interval_sec(self) -> int:
        ...

    @property
    @abstractmethod
    def output_format(self) -> str:
        ...

    @property
    @abstractmethod
    def max_retry(self) -> int:
        ...

    @property
    @abstractmethod
    def data_input_dir(self) -> str:
        ...

    @property
    @abstractmethod
    def data_output_dir(self) -> str:
        ...

    @property
    @abstractmethod
    def report_output_dir(self) -> str:
        ...
