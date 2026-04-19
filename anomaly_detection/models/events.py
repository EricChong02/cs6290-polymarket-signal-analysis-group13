"""
异常事件数据模型
================
定义单个异常事件的数据结构，用于在检测流程中传递异常信息。
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from anomaly_detection.models.enums import AnomalyType


@dataclass
class AnomalyEvent:
    """
    单个异常事件的数据类。

    描述:
        封装一次异常检测中识别出的单个异常事件的完整信息，
        包括发生时间、所属市场、异常类型、严重程度等。
        由各检测器生成，汇总到 DetectionResult 中。

    核心字段 (Milestone 1 8核心字段对齐):
        market_id    (str)              - 市场唯一标识符（如 "POLY_001"）
        timestamp    (datetime)         - 异常发生的时间戳
        anomaly_type (AnomalyType)      - 异常类型标签（9种威胁类型 from threat_model_v3）
        severity     (float)            - 严重程度评分 [0.0, 1.0]，越高越严重
        yes_price    (float)            - YES选项赔率（0-1）
        no_price     (float)            - NO选项赔率（0-1）
        volume_24h   (float)            - 24小时成交量（USD）
        liquidity    (float)            - 市场总流动性（USD）

    检测指标字段:
        z_score      (Optional[float])  - Z-score 值（仅 ZScoreDetector 产生时有值）
        volume_ratio (Optional[float])  - 成交量比值（仅 VolumeDetector 产生时有值）
        odds_change  (Optional[float])  - 5分钟赔率变动百分比
        confidence   (Optional[float])  - 检测置信度

    威胁模型扩展字段 (threat_model_v3):
        cancel_rate       (Optional[float])  - 撤单率（虚假挂单检测）
        trade_count       (Optional[int])    - 交易笔数
        trade_direction   (Optional[str])    - 交易方向

    元数据:
        description  (str)              - 异常事件的人类可读描述
        source       (str)              - 产生该事件的检测器名称（如 "ZScoreDetector"）

    注意事项:
        - severity 由 ConfidenceCalculator 根据多检测器融合结果计算
        - z_score 和 volume_ratio 可能为 None，取决于哪个检测器产生了该事件
        - description 用于日志和报告输出，应简洁明了
    """
    market_id: str
    timestamp: datetime
    anomaly_type: AnomalyType
    severity: float
    yes_price: float
    no_price: float
    volume_24h: float = 0.0
    liquidity: float = 0.0
    z_score: Optional[float] = None
    volume_ratio: Optional[float] = None
    odds_change: Optional[float] = None
    confidence: Optional[float] = None
    cancel_rate: Optional[float] = None
    trade_count: Optional[int] = None
    trade_direction: Optional[str] = None
    description: str = ""
    source: str = ""
