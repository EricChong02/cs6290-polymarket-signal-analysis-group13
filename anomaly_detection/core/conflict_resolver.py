"""
冲突解决器
=========
处理多个检测器结果之间的冲突，实现降级逻辑和冲突解决策略。
当 Z-Score 检测器失败时自动降级到 Threshold 兜底检测器。
"""

import logging
from typing import Tuple

from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


class ConflictResolver:
    """
    检测器冲突解决器。

    描述:
        处理 Primary（Z-Score）、Secondary（Volume）、Fallback（Threshold）
        三个检测器结果之间的冲突，实现降级逻辑和冲突解决策略。

    核心策略:
        1. 降级策略: Z-Score 失败 → 自动降级到 Threshold
        2. 冲突策略: 两者冲突 → 置信度加权投票
        3. 一致策略: 两者一致 → 直接采用，提升置信度

    构造参数:
        z_weight (float) - Z-Score 检测器在冲突加权中的权重，默认 0.65
        v_weight (float) - Volume 检测器在冲突加权中的权重，默认 0.35
    """

    def __init__(self, z_weight: float = 0.65, v_weight: float = 0.35):
        self._z_weight = z_weight
        self._v_weight = v_weight

    def _is_result_valid(self, result: DetectionResult | None) -> bool:
        """
        检查检测结果是否有效。

        输入:
            result (DetectionResult | None) - 检测器结果

        输出:
            bool - 有效返回 True
        """
        if result is None:
            return False
        return result.status in (DetectionStatus.OK, DetectionStatus.FALLBACK)

    def resolve(
        self,
        z_result: DetectionResult | None,
        v_result: DetectionResult | None,
        t_result: DetectionResult | None,
    ) -> Tuple[DetectionResult, bool]:
        """
        解决多个检测器结果之间的冲突，返回融合后的最终结果。

        输入:
            z_result (DetectionResult | None) - Z-Score 主检测器结果，可能为 None（失败）
            v_result (DetectionResult | None) - Volume 辅助检测器结果，可能为 None
            t_result (DetectionResult | None) - Threshold 兜底检测器结果，仅在 Z-Score 失败时被调用

        输出:
            Tuple[DetectionResult, bool] - (融合后的检测结果, 是否触发了降级)

        算法步骤:
            1. 检查 z_result 是否有效（非 None 且 status 不是 ERROR/INSUFFICIENT_DATA）
            2. 若 z_result 无效 → 降级：直接返回 t_result，fallback=True
            3. 若 z_result 有效但 v_result 无效 → 直接返回 z_result
            4. 若两者均有效：
               a. 检查 is_anomaly 判定是否一致
               b. 一致 → 采用该判定，置信度 = max(z_conf, v_conf) * 1.1（上限 1.0）
               c. 不一致 → 加权投票：
                  - 加权分数 = z_is_anomaly * z_weight + v_is_anomaly * v_weight
                  - 若加权分数 >= 0.5 → 判定为异常
                  - 置信度 = |加权分数 - 0.5| * 2
               d. anomaly_type 采用置信度更高的检测器的结果
            5. 返回融合结果和降级标志

        注意事项:
            - t_result 可能为 None（当 Z-Score 成功时，Threshold 未被调用）
            - 降级时 fallback_reason 设置为 "zscore_failed" 或 "insufficient_data"
            - 加权投票确保权重高的检测器意见占优，但不是绝对独裁
        """
        # 检查Z-Score是否有效
        z_valid = self._is_result_valid(z_result)
        v_valid = self._is_result_valid(v_result)

        # 情况1：Z-Score无效，需要降级到Threshold
        if not z_valid:
            # 此时 t_result 必须存在
            if t_result is None:
                logger.error("Z-Score failed but Threshold fallback result is None")
                # 返回一个 ERROR 状态的结果
                return DetectionResult(
                    market_id="unknown",
                    timestamp=z_result.timestamp if z_result else None,
                    is_anomaly=False,
                    anomaly_type=AnomalyType.NORMAL,
                    confidence=0.0,
                    detection_status=DetectionStatus.ERROR,
                    error_message="Z-Score failed and no fallback available"
                ), True
            logger.info("Z-Score detector failed, falling back to Threshold detector")
            t_result.fallback = True
            t_result.fallback_reason = "zscore_failed"
            t_result.detection_status = DetectionStatus.FALLBACK
            return t_result, True

        # 情况2：只有Z-Score有效（v_result 无效或 None）
        if not v_valid:
            return z_result, False

        # 情况3：两者都有效，融合结果
        z_anomaly = z_result.is_anomaly
        v_anomaly = v_result.is_anomaly

        if z_anomaly == v_anomaly:
            # 判定一致，增强置信度
            final_confidence = min(max(z_result.confidence, v_result.confidence) * 1.1, 1.0)
            # 选择置信度更高的检测器的异常类型
            if z_result.confidence >= v_result.confidence:
                anomaly_type = z_result.anomaly_type
                z_score = z_result.z_score
                volume_ratio = v_result.volume_ratio
            else:
                anomaly_type = v_result.anomaly_type
                z_score = z_result.z_score
                volume_ratio = v_result.volume_ratio

            merged_result = DetectionResult(
                market_id=z_result.market_id,
                timestamp=max(z_result.timestamp, v_result.timestamp),
                is_anomaly=z_anomaly,
                anomaly_type=anomaly_type,
                confidence=final_confidence,
                z_score=z_score,
                volume_ratio=volume_ratio,
                fallback=False,
                detection_status=DetectionStatus.OK,
                review_required=final_confidence < 0.6,  # 临时值，后面会被覆盖
                events=z_result.events + v_result.events,
            )
            return merged_result, False
        else:
            # 判定不一致，加权投票
            z_score = 1.0 if z_anomaly else 0.0
            v_score = 1.0 if v_anomaly else 0.0
            weighted_score = z_score * self._z_weight + v_score * self._v_weight

            final_is_anomaly = weighted_score >= 0.5
            final_confidence = abs(weighted_score - 0.5) * 2

            # 选择权重更高的检测器的结果
            if final_is_anomaly == z_anomaly:
                anomaly_type = z_result.anomaly_type
            else:
                anomaly_type = v_result.anomaly_type

            merged_result = DetectionResult(
                market_id=z_result.market_id,
                timestamp=max(z_result.timestamp, v_result.timestamp),
                is_anomaly=final_is_anomaly,
                anomaly_type=anomaly_type,
                confidence=final_confidence,
                z_score=z_result.z_score,
                volume_ratio=v_result.volume_ratio,
                fallback=False,
                detection_status=DetectionStatus.OK,
                review_required=final_confidence < 0.6,  # 临时值，后面会被覆盖
                events=z_result.events + v_result.events,
            )
            return merged_result, False

    def _should_fallback(self, z_result: DetectionResult | None) -> bool:
        """
        判断是否需要触发降级逻辑。

        输入:
            z_result (DetectionResult | None) - Z-Score 检测器结果

        输出:
            bool - 需要降级返回 True

        功能:
            检查 Z-Score 结果是否有效：
            - None → 需要降级
            - status == ERROR → 需要降级
            - status == INSUFFICIENT_DATA → 需要降级
            - 其他 → 不需要降级

        注意事项:
            - status == FALLBACK 不触发降级（那是 Z-Score 内部的降级）
        """
        if z_result is None:
            return True
        return z_result.status in (DetectionStatus.ERROR, DetectionStatus.INSUFFICIENT_DATA)

    def _weighted_vote(
        self, z_result: DetectionResult, v_result: DetectionResult
    ) -> Tuple[bool, float, AnomalyType]:
        """
        执行加权投票，解决 Z-Score 和 Volume 检测器的冲突。

        输入:
            z_result (DetectionResult) - Z-Score 检测器有效结果
            v_result (DetectionResult) - Volume 检测器有效结果

        输出:
            Tuple[bool, float, AnomalyType] - (is_anomaly, confidence, anomaly_type)

        算法:
            1. 将 is_anomaly 转换为数值（True=1.0, False=0.0）
            2. 计算加权分数 = z_score * z_weight + v_score * v_weight
            3. is_anomaly = 加权分数 >= 0.5
            4. confidence = |加权分数 - 0.5| * 2（将 0.5~1.0 映射到 0.0~1.0）
            5. anomaly_type 采用置信度更高的检测器的结果

        注意事项:
            - 置信度计算确保只有当加权分数明显偏离 0.5 时才有高置信度
            - 若两检测器置信度相同，优先采用 Z-Score 的 anomaly_type
        """
        # 1. 转换为数值
        z_score = 1.0 if z_result.is_anomaly else 0.0
        v_score = 1.0 if v_result.is_anomaly else 0.0

        # 2. 计算加权分数
        weighted_score = z_score * self._z_weight + v_score * self._v_weight

        # 3. 判定是否异常
        is_anomaly = weighted_score >= 0.5

        # 4. 计算置信度
        confidence = abs(weighted_score - 0.5) * 2

        # 5. 选择异常类型
        if z_result.confidence >= v_result.confidence:
            anomaly_type = z_result.anomaly_type
        else:
            anomaly_type = v_result.anomaly_type

        return is_anomaly, confidence, anomaly_type
