"""
检测结果数据模型
================
定义融合决策引擎输出的标准化检测结果结构。
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.events import AnomalyEvent


@dataclass
class DetectionResult:
    """
    单次检测的完整结果数据类。

    描述:
        封装 FusionDecisionEngine 对一条/一批市场数据执行融合检测后的完整输出。
        包含是否异常的判定、异常类型、置信度、降级信息等，
        是本模块对外输出的核心数据结构。

    字段说明:
        market_id        (str)              - 市场唯一标识符
        timestamp        (datetime)         - 检测执行的时间戳
        is_anomaly       (bool)             - 最终判定：是否为异常
        anomaly_type     (AnomalyType)      - 异常类型标签
        confidence       (float)            - 融合置信度 [0.0, 1.0]
        z_score          (Optional[float])  - Primary 检测器的 Z-score 值
        volume_ratio     (Optional[float])  - Secondary 检测器的成交量比值
        fallback         (bool)             - 是否触发了降级逻辑
        fallback_reason  (Optional[str])    - 降级原因（如 "insufficient_data" / "zero_std"）
        detection_status (DetectionStatus)  - 检测状态（OK / INSUFFICIENT_DATA / ERROR / FALLBACK）
        review_required  (bool)             - 是否需要人工复核（置信度过低时为 True）
        events           (List[AnomalyEvent]) - 检测过程中产生的所有异常事件列表

    注意事项:
        - 当 detection_status 为 ERROR 时，is_anomaly 不可信，应忽略
        - fallback=True 时结果仍可用，但需在报告中注明使用了兜底检测器
        - review_required=True 表示置信度低于 fusion.min_confidence 阈值
        - events 列表可能为空（正常数据）或包含多个事件（批量检测时）
    """
    market_id: str
    timestamp: datetime
    is_anomaly: bool
    anomaly_type: AnomalyType
    confidence: float
    z_score: Optional[float] = None
    volume_ratio: Optional[float] = None
    fallback: bool = False
    fallback_reason: Optional[str] = None
    detection_status: DetectionStatus = DetectionStatus.OK
    review_required: bool = False
    events: List[AnomalyEvent] = field(default_factory=list)
    error_message: Optional[str] = None

    @property
    def status(self) -> DetectionStatus:
        """status 是 detection_status 的别名。"""
        return self.detection_status
