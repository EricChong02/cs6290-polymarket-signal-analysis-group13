"""
检测器抽象基类
==============
所有检测器的公共基类，实现 IDetector 接口，
提供通用的防御性检查和错误处理逻辑。
"""

import logging
from abc import abstractmethod
from datetime import datetime

import pandas as pd

from anomaly_detection.interfaces.detector import IDetector
from anomaly_detection.models.enums import AnomalyType, DetectionStatus
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)

# Milestone 1 标准化数据模型中定义的8个核心字段
REQUIRED_COLUMNS = ["market_id", "timestamp", "yes_price", "no_price", "24h_volume", "liquidity", "category", "odds_change"]


class BaseDetector(IDetector):
    """
    检测器抽象基类。

    描述:
        为所有检测器提供通用的输入校验、错误处理和日志记录逻辑。
        子类只需实现 _do_detect() 方法即可，无需重复处理边界情况。

    方法:
        detect(df) -> DetectionResult
            公共入口，执行输入校验后委托给 _do_detect()。
            捕获所有未预期异常，返回 ERROR 状态而非崩溃。

        _do_detect(df) -> DetectionResult  [抽象方法]
            子类实现的实际检测逻辑。

        _validate_input(df) -> DetectionResult | None
            校验输入 DataFrame 的有效性。
            返回 None 表示校验通过，否则返回错误 DetectionResult。

    注意事项:
        - detect() 是模板方法，子类不应覆盖
        - 所有异常均在 detect() 中捕获，保证不向上层抛出未处理异常
        - _validate_input() 检查 DataFrame 非空且包含必需列
    """

    def detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        模板方法：输入校验 → 执行检测 → 异常兜底。

        输入:
            df (pd.DataFrame) - 标准化市场数据

        输出:
            DetectionResult - 检测结果（正常/异常/错误）

        功能:
            1. 调用 _validate_input() 校验输入数据
            2. 校验失败则直接返回错误结果
            3. 校验通过则调用子类的 _do_detect() 执行实际检测
            4. 捕获 _do_detect() 中的任何未预期异常，返回 ERROR 状态

        注意事项:
            - 子类不应覆盖此方法，应实现 _do_detect()
            - 任何情况下都不会抛出异常
        """
        # 输入校验
        validation_error = self._validate_input(df)
        if validation_error:
            return validation_error

        # 执行实际检测，捕获所有异常
        try:
            return self._do_detect(df)
        except Exception as e:
            logger.error(f"Detector {self.name} failed: {e}", exc_info=True)
            market_id = df["market_id"].iloc[0] if "market_id" in df.columns and not df.empty else "unknown"
            timestamp = pd.Timestamp.now()
            return DetectionResult(
                market_id=market_id,
                timestamp=timestamp,
                is_anomaly=False,
                anomaly_type=AnomalyType.UNKNOWN,
                confidence=0.0,
                detection_status=DetectionStatus.ERROR,
                fallback_reason=f"detector_error: {str(e)}",
            )

    @property
    @abstractmethod
    def name(self) -> str:
        """返回检测器名称标识符，如 'ZScoreDetector'。"""
        ...

    @abstractmethod
    def _do_detect(self, df: pd.DataFrame) -> DetectionResult:
        """
        子类实现的实际检测逻辑。

        输入:
            df (pd.DataFrame) - 已通过校验的标准化市场数据

        输出:
            DetectionResult - 检测结果

        注意事项:
            - 调用时输入数据已通过 _validate_input() 校验
            - 子类仍需处理自身算法相关的边界情况（如数据点不足）
        """
        ...

    def _validate_input(self, df: pd.DataFrame) -> DetectionResult | None:
        """
        校验输入 DataFrame 的有效性。

        输入:
            df (pd.DataFrame) - 待校验的数据

        输出:
            None             - 校验通过
            DetectionResult  - 校验失败时返回带 ERROR 状态的结果

        功能:
            1. 检查 df 是否为 None 或空 DataFrame
            2. 检查是否包含 REQUIRED_COLUMNS 中定义的必需列
            3. 校验失败时记录警告日志并返回错误结果

        注意事项:
            - 只检查列名存在性，不检查数据类型
            - 缺失列名会记录到日志中便于排查
        """
        if df is None or df.empty:
            logger.warning("Input DataFrame is empty or None")
            return DetectionResult(
                market_id="unknown",
                timestamp=pd.Timestamp.now(),
                is_anomaly=False,
                anomaly_type=AnomalyType.UNKNOWN,
                confidence=0.0,
                detection_status=DetectionStatus.ERROR,
                fallback_reason="empty_dataframe",
            )

        missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing_columns:
            error_msg = f"Missing required columns: {missing_columns}"
            logger.warning(error_msg)
            market_id = df["market_id"].iloc[0] if "market_id" in df.columns else "unknown"
            timestamp = df["timestamp"].iloc[-1] if "timestamp" in df.columns else pd.Timestamp.now()
            return DetectionResult(
                market_id=market_id,
                timestamp=timestamp,
                is_anomaly=False,
                anomaly_type=AnomalyType.UNKNOWN,
                confidence=0.0,
                detection_status=DetectionStatus.ERROR,
                fallback_reason=f"missing_columns: {missing_columns}",
            )

        return None
