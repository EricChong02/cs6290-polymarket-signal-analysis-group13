"""
检测器抽象接口
==============
定义所有检测器必须实现的统一接口，是依赖注入和融合决策引擎的核心契约。
"""

from abc import ABC, abstractmethod

import pandas as pd

from anomaly_detection.models.result import DetectionResult


class IDetector(ABC):
    """
    检测器统一接口。

    描述:
        所有检测器（ZScoreDetector、VolumeDetector、ThresholdDetector）
        必须实现此接口。FusionDecisionEngine 通过此接口调用各检测器，
        实现检测器的可插拔和可替换。

    方法:
        detect(df) -> DetectionResult
            对输入的标准化市场数据执行异常检测。

        name() -> str
            返回检测器名称，用于日志和结果标注。

    注意事项:
        - detect() 不应修改输入 DataFrame
        - detect() 在任何异常情况下都不应抛出未捕获异常，
          应返回带有 ERROR 状态的 DetectionResult
        - 各检测器应在内部处理数据不足等边界情况
    """

    @abstractmethod
    def detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        执行异常检测。

        输入:
            df (pd.DataFrame) - 成员1号提供的标准化市场数据，必须包含以下列:
                - market_id  (str):   市场唯一标识
                - timestamp  (datetime): 时间戳
                - price      (float): 赔率/价格
                - volume     (float): 成交量
                - liquidity  (float): 流动性

        输出:
            DetectionResult - 包含是否异常、异常类型、置信度等完整检测结果

        功能:
            根据各检测器自身的算法逻辑，对输入数据进行异常判定，
            并返回标准化的检测结果。

        注意事项:
            - 输入 DataFrame 可能为空或列缺失，需做防御性检查
            - 数据不足时应返回 INSUFFICIENT_DATA 状态而非抛异常
        """
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """返回检测器名称标识符，如 'ZScoreDetector'。"""
        ...
