"""
融合决策引擎
===========
异常检测模块的核心，协调三个检测器的执行，处理冲突和降级，
输出标准化的 DetectionResult。
"""

import logging
from datetime import datetime

import pandas as pd

from anomaly_detection.core.conflict_resolver import ConflictResolver
from anomaly_detection.core.confidence_calculator import ConfidenceCalculator
from anomaly_detection.interfaces.config import IFusionConfig
from anomaly_detection.interfaces.container import DetectorContainer
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.events import AnomalyEvent
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


class FusionDecisionEngine:
    """
    融合决策引擎。

    描述:
        异常检测模块的核心组件，协调 Primary（Z-Score）、Secondary（Volume）、
        Fallback（Threshold）三个检测器的执行，通过 ConflictResolver 解决冲突，
        通过 ConfidenceCalculator 计算融合置信度，输出标准化 DetectionResult。

    构造参数:
        container (DetectorContainer) - 依赖注入容器，包含所有检测器和配置
        config (IFusionConfig) - 融合引擎配置

    核心流程:
        1. 并行调用 Z-Score 和 Volume 检测器
        2. 若 Z-Score 失败，调用 Threshold 兜底检测器
        3. 通过 ConflictResolver 解决冲突/执行降级
        4. 通过 ConfidenceCalculator 计算最终置信度
        5. 构建并返回 DetectionResult
    """

    def __init__(self, container: DetectorContainer, config: IFusionConfig):
        self._container = container
        self._config = config
        self._conflict_resolver = ConflictResolver(
            z_weight=config.conflict_weight_z,
            v_weight=config.conflict_weight_v,
        )
        self._confidence_calculator = ConfidenceCalculator(
            min_confidence=config.min_confidence
        )

    def detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        执行融合异常检测。

        输入:
            df (pd.DataFrame) - 成员1号提供的标准化市场数据

        输出:
            DetectionResult - 融合后的完整检测结果

        算法步骤:
            1. 提取 market_id 和最新 timestamp
            2. 调用 Z-Score 主检测器，捕获任何异常
            3. 调用 Volume 辅助检测器，捕获任何异常
            4. 判断是否需要降级：
               - 若 Z-Score 失败 → 调用 Threshold 兜底检测器
               - 否则 Threshold 设为 None（不调用，节省计算）
            5. 调用 ConflictResolver.resolve() 解决冲突/执行降级
            6. 若未降级且需要融合置信度，调用 ConfidenceCalculator
            7. 生成 AnomalyEvent 列表
            8. 构建完整 DetectionResult

        注意事项:
            - 单个检测器失败不会导致整体失败（除非全部失败）
            - Threshold 检测器仅在需要时才调用（懒加载）
            - 任何步骤的异常都捕获并返回 ERROR 状态的 DetectionResult
            - 返回结果一定包含 is_anomaly、anomaly_type、confidence 三个核心字段
        """
        try:
            # 1. 提取基本信息
            if df.empty:
                return DetectionResult(
                    market_id="unknown",
                    timestamp=datetime.now(),
                    detection_status=DetectionStatus.ERROR,
                    is_anomaly=False,
                    anomaly_type=AnomalyType.NORMAL,
                    confidence=0.0,
                    error_message="Empty input dataframe"
                )

            latest_row = df.iloc[-1]
            market_id = latest_row.get('market_id', 'unknown')
            timestamp = latest_row.get('timestamp', datetime.now())

            # 2-4. 调用检测器，处理降级
            z_result, v_result, t_result = self._detect_with_fallback(df)

            # 5. 解决冲突和降级
            # resolve 返回 (DetectionResult, bool)，其中 bool 表示是否触发降级
            resolved_result_tuple = self._conflict_resolver.resolve(
                z_result=z_result,
                v_result=v_result,
                t_result=t_result
            )
            # 解包结果
            if isinstance(resolved_result_tuple, tuple):
                resolved_result, is_fallback = resolved_result_tuple
            else:
                # 兼容旧版本返回值
                resolved_result = resolved_result_tuple
                is_fallback = resolved_result.fallback

            # 6. 计算融合置信度（如果未降级）
            final_confidence = resolved_result.confidence
            if not is_fallback and not resolved_result.fallback:
                z_conf = z_result.confidence if z_result else None
                v_conf = v_result.confidence if v_result else None
                agreed = (z_result is not None and v_result is not None and
                         z_result.is_anomaly == v_result.is_anomaly and
                         z_result.anomaly_type == v_result.anomaly_type)
                final_confidence = self._confidence_calculator.calculate_final_confidence(
                    z_conf=z_conf,
                    v_conf=v_conf,
                    agreed=agreed
                )

            # 更新置信度
            resolved_result.confidence = final_confidence

            # 判断是否需要人工复核
            resolved_result.review_required = self._confidence_calculator.needs_review(final_confidence)

            # 7. 生成异常事件
            events = self._build_anomaly_events(
                df=df,
                final_result=resolved_result,
                z_result=z_result,
                v_result=v_result
            )
            resolved_result.events = events

            # 8. 补充基本信息
            resolved_result.market_id = market_id
            resolved_result.timestamp = timestamp
            resolved_result.z_result = z_result
            resolved_result.v_result = v_result
            resolved_result.t_result = t_result

            return resolved_result

        except Exception as e:
            logger.error(f"Fusion detection failed: {str(e)}", exc_info=True)
            return DetectionResult(
                market_id="unknown",
                timestamp=datetime.now(),
                detection_status=DetectionStatus.ERROR,
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.0,
                error_message=f"Fusion engine error: {str(e)}"
            )

    def _detect_with_fallback(
        self, df: pd.DataFrame
    ) -> tuple:
        """
        调用三个检测器，处理降级逻辑。

        输入:
            df (pd.DataFrame) - 标准化市场数据

        输出:
            tuple (z_result, v_result, t_result) - 三个检测器的结果

        功能:
            1. 调用 Z-Score 检测器，捕获异常，失败时返回 None
            2. 调用 Volume 检测器，捕获异常，失败时返回 None
            3. 若 Z-Score 失败，调用 Threshold 兜底检测器
            4. 返回三个结果的元组

        注意事项:
            - 捕获所有检测器异常，记录错误日志，不向上抛出
            - Z-Score/Volume 失败时返回 None，而非 ERROR 状态的 DetectionResult
            - Threshold 仅在 Z-Score 失败时调用
        """
        z_result = None
        v_result = None
        t_result = None

        # 调用 Z-Score 主检测器
        try:
            z_result = self._container.primary_detector.detect(df)
        except Exception as e:
            logger.error(f"Z-Score detector failed: {str(e)}", exc_info=True)

        # 调用 Volume 辅助检测器
        try:
            v_result = self._container.secondary_detector.detect(df)
        except Exception as e:
            logger.error(f"Volume detector failed: {str(e)}", exc_info=True)

        # 若 Z-Score 失败，调用 Threshold 兜底检测器
        if z_result is None or z_result.status == DetectionStatus.ERROR:
            try:
                t_result = self._container.fallback_detector.detect(df)
            except Exception as e:
                logger.error(f"Threshold detector failed: {str(e)}", exc_info=True)

        return z_result, v_result, t_result

    def _build_anomaly_events(
        self,
        df: pd.DataFrame,
        final_result: DetectionResult,
        z_result: DetectionResult | None,
        v_result: DetectionResult | None,
    ) -> list[AnomalyEvent]:
        """
        根据检测结果构建异常事件列表。

        输入:
            df           (pd.DataFrame)            - 原始市场数据
            final_result (DetectionResult)         - 融合后的最终结果
            z_result     (DetectionResult | None)  - Z-Score 结果
            v_result     (DetectionResult | None)  - Volume 结果

        输出:
            list[AnomalyEvent] - 异常事件列表（可能为空）

        功能:
            1. 若 is_anomaly=False，返回空列表
            2. 否则创建 AnomalyEvent：
               - 从 df 提取最新的 price、volume、market_id、timestamp
               - 从 final_result 获取 anomaly_type、severity
               - 从 z_result/v_result 提取 z_score、volume_ratio
               - 生成人类可读 description
               - source 设为 "FusionDecisionEngine"

        注意事项:
            - severity 通过 ConfidenceCalculator.calculate_severity() 计算
            - 即使 is_anomaly=True，events 列表也可能只有一个事件
              （代表这批数据中最严重的异常）
        """
        if not final_result.is_anomaly:
            return []

        # 提取最新数据 (Milestone 1 核心字段)
        latest_row = df.iloc[-1]
        market_id = latest_row.get('market_id', 'unknown')
        timestamp = latest_row.get('timestamp', datetime.now())
        yes_price = latest_row.get('yes_price', 0.0)
        no_price = latest_row.get('no_price', 0.0)
        volume_24h = latest_row.get('24h_volume', 0.0)
        liquidity = latest_row.get('liquidity', 0.0)

        # 提取额外指标
        z_score = z_result.z_score if z_result and hasattr(z_result, 'z_score') else None
        volume_ratio = v_result.volume_ratio if v_result and hasattr(v_result, 'volume_ratio') else None

        # 计算严重程度
        severity = self._confidence_calculator.calculate_severity(
            anomaly_type=final_result.anomaly_type,
            confidence=final_result.confidence,
            z_score=z_score,
            volume_ratio=volume_ratio
        )

        # 生成描述
        anomaly_type_str = final_result.anomaly_type.value if hasattr(final_result.anomaly_type, 'value') else str(final_result.anomaly_type)
        description = (
            f"Detected {anomaly_type_str} anomaly in market {market_id} "
            f"at {timestamp}. Confidence: {final_result.confidence:.2f}, Severity: {severity:.2f}. "
            f"YES: {yes_price:.4f}, NO: {no_price:.4f}, Volume: {volume_24h:.2f}, Liquidity: {liquidity:.2f}"
        )
        if z_score is not None:
            description += f", Z-Score: {z_score:.2f}"
        if volume_ratio is not None:
            description += f", Volume Ratio: {volume_ratio:.2f}"

        # 创建事件 (使用 Milestone 1 核心字段)
        event = AnomalyEvent(
            market_id=market_id,
            timestamp=timestamp,
            anomaly_type=final_result.anomaly_type,
            confidence=final_result.confidence,
            severity=severity,
            yes_price=yes_price,
            no_price=no_price,
            volume_24h=volume_24h,
            liquidity=liquidity,
            z_score=z_score,
            volume_ratio=volume_ratio,
            description=description,
            source="FusionDecisionEngine"
        )

        return [event]
