"""
性能评估器
=========
计算检测算法的 FPR（误判率）、TPR（准确率）等指标，
生成 M2 验证报告，支撑成员3号的闭环验证。
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from anomaly_detection.models.enums import AnomalyType
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


@dataclass
class EvaluationMetrics:
    """
    性能评估指标数据类。

    字段说明:
        total_samples   (int)   - 总样本数
        true_positives  (int)   - 真正例数（检测为异常且实际为异常）
        false_positives (int)   - 假正例数（检测为异常但实际为正常）
        true_negatives  (int)   - 真负例数（检测为正常且实际为正常）
        false_negatives (int)   - 假负例数（检测为正常但实际为异常）
        tpr             (float) - 真正率/召回率 = TP / (TP + FN)
        fpr             (float) - 假正率 = FP / (FP + TN)
        precision       (float) - 精确率 = TP / (TP + FP)
        f1_score        (float) - F1 分数 = 2 * (P * R) / (P + R)
        accuracy        (float) - 准确率 = (TP + TN) / Total
    """
    total_samples: int
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    tpr: float
    fpr: float
    precision: float
    f1_score: float
    accuracy: float


@dataclass
class PerAnomalyTypeMetrics:
    """
    每种异常类型的细分指标。

    字段说明:
        anomaly_type (AnomalyType) - 异常类型
        precision    (float)       - 该类型的精确率
        recall       (float)       - 该类型的召回率
        f1_score     (float)       - 该类型的 F1 分数
        support      (int)         - 该类型的实际样本数
    """
    anomaly_type: AnomalyType
    precision: float
    recall: float
    f1_score: float
    support: int


class PerformanceEvaluator:
    """
    检测性能评估器。

    描述:
        对比检测结果与基准标签（Ground Truth），计算 FPR、TPR、F1 等指标，
        生成 M2 验证报告，支撑成员3号的闭环验证。

    核心功能:
        1. 计算二分类指标（TP/FP/TN/FN、TPR、FPR、Precision、F1）
        2. 计算每种异常类型的细分指标
        3. 生成 JSON 格式的验证报告

    注意事项:
        - 基准标签由成员1号提供（或合成数据生成）
        - 报告写入成员3号指定的闭环验证目录
    """

    def __init__(self):
        pass

    def evaluate(
        self,
        detection_results: List[DetectionResult],
        ground_truth: pd.DataFrame,
    ) -> Tuple[EvaluationMetrics, List[PerAnomalyTypeMetrics]]:
        """
        执行性能评估。

        输入:
            detection_results (List[DetectionResult]) - 检测器输出的结果列表
            ground_truth    (pd.DataFrame)             - 基准标签 DataFrame，必须包含:
                - market_id (str): 市场ID
                - timestamp (datetime): 时间戳
                - is_anomaly (bool): 是否为异常
                - anomaly_type (str): 异常类型（可选）

        输出:
            Tuple[EvaluationMetrics, List[PerAnomalyTypeMetrics]] - (整体指标, 各类型细分指标)

        算法步骤:
            1. 将 detection_results 转换为 DataFrame
            2. 与 ground_truth 按 (market_id, timestamp) 对齐
            3. 计算混淆矩阵（TP/FP/TN/FN）
            4. 计算整体指标（TPR、FPR、Precision、F1、Accuracy）
            5. 按 anomaly_type 分组，计算各类型的细分指标
            6. 返回整体指标和细分指标

        注意事项:
            - 对齐时只保留两者都存在的样本
            - ground_truth 中 anomaly_type 列可选，缺失时只计算二分类指标
            - 样本量过少时（< 100）记录警告日志
        """
        # 1. 将检测结果转换为DataFrame
        results_data = []
        for res in detection_results:
            results_data.append({
                "market_id": res.market_id,
                "timestamp": res.timestamp,
                "pred_is_anomaly": res.is_anomaly,
                "pred_anomaly_type": res.anomaly_type,
            })
        results_df = pd.DataFrame(results_data)

        if results_df.empty:
            raise ValueError("No detection results provided")

        # 2. 与ground truth对齐
        required_columns = ["market_id", "timestamp", "is_anomaly"]
        for col in required_columns:
            if col not in ground_truth.columns:
                raise ValueError(f"Ground truth missing required column: {col}")

        # 确保timestamp类型一致
        results_df["timestamp"] = pd.to_datetime(results_df["timestamp"])
        ground_truth["timestamp"] = pd.to_datetime(ground_truth["timestamp"])

        # 按market_id和timestamp合并
        merged_df = pd.merge(
            results_df,
            ground_truth,
            on=["market_id", "timestamp"],
            how="inner"
        )

        if len(merged_df) < 100:
            logger.warning(f"Small sample size for evaluation: {len(merged_df)} samples, results may be unreliable")

        if merged_df.empty:
            logger.warning("No matching samples between detection results and ground truth")
            empty_metrics = EvaluationMetrics(
                total_samples=0,
                true_positives=0,
                false_positives=0,
                true_negatives=0,
                false_negatives=0,
                tpr=0.0,
                fpr=0.0,
                precision=0.0,
                f1_score=0.0,
                accuracy=0.0,
            )
            return empty_metrics, []

        # 3. 计算整体二分类指标
        y_true = merged_df["is_anomaly"].tolist()
        y_pred = merged_df["pred_is_anomaly"].tolist()
        overall_metrics = self._compute_metrics(y_true, y_pred)

        # 4. 计算各类型细分指标（如果ground truth有anomaly_type列）
        per_type_metrics = []
        if "anomaly_type" in ground_truth.columns:
            # 转换真实类型为AnomalyType枚举
            y_true_types = []
            for t in merged_df["anomaly_type"]:
                if pd.isna(t) or t in (None, "normal", AnomalyType.NORMAL):
                    y_true_types.append(None)
                else:
                    try:
                        y_true_types.append(AnomalyType(t) if isinstance(t, str) else t)
                    except ValueError:
                        y_true_types.append(None)

            y_pred_types = merged_df["pred_anomaly_type"].tolist()
            per_type_metrics = self._compute_per_type_metrics(y_true_types, y_pred_types)

        return overall_metrics, per_type_metrics

    def _compute_metrics(
        self,
        y_true: List[bool],
        y_pred: List[bool],
    ) -> EvaluationMetrics:
        """
        计算二分类评估指标。

        输入:
            y_true (List[bool]) - 真实标签列表
            y_pred (List[bool]) - 预测标签列表

        输出:
            EvaluationMetrics - 完整的评估指标

        计算公式:
            TP = 预测为True 且 真实为True
            FP = 预测为True 且 真实为False
            TN = 预测为False 且 真实为False
            FN = 预测为False 且 真实为True

            TPR (Recall) = TP / (TP + FN)
            FPR = FP / (FP + TN)
            Precision = TP / (TP + FP)
            F1 = 2 * (Precision * Recall) / (Precision + Recall)
            Accuracy = (TP + TN) / Total

        注意事项:
            - 除零保护：分母为零时对应指标设为 0.0
            - y_true 和 y_pred 长度必须相同
        """
        if len(y_true) != len(y_pred):
            raise ValueError("y_true and y_pred must have the same length")

        tp = 0  # 真正例
        fp = 0  # 假正例
        tn = 0  # 真负例
        fn = 0  # 假负例

        for true, pred in zip(y_true, y_pred):
            if true and pred:
                tp += 1
            elif not true and pred:
                fp += 1
            elif not true and not pred:
                tn += 1
            elif true and not pred:
                fn += 1

        total = tp + fp + tn + fn

        # 计算指标，带除零保护
        tpr = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tpr
        f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        accuracy = (tp + tn) / total if total > 0 else 0.0

        return EvaluationMetrics(
            total_samples=total,
            true_positives=tp,
            false_positives=fp,
            true_negatives=tn,
            false_negatives=fn,
            tpr=tpr,
            fpr=fpr,
            precision=precision,
            f1_score=f1_score,
            accuracy=accuracy,
        )

    def _compute_per_type_metrics(
        self,
        y_true_types: List[Optional[AnomalyType]],
        y_pred_types: List[AnomalyType],
    ) -> List[PerAnomalyTypeMetrics]:
        """
        计算每种异常类型的细分指标。

        输入:
            y_true_types (List[Optional[AnomalyType]]) - 真实异常类型列表
            y_pred_types (List[AnomalyType])            - 预测异常类型列表

        输出:
            List[PerAnomalyTypeMetrics] - 每种异常类型的指标列表

        算法:
            对每种 AnomalyType：
                - TP = 预测为该类型 且 真实为该类型
                - FP = 预测为该类型 且 真实非该类型
                - FN = 预测非该类型 且 真实为该类型
                - Precision = TP / (TP + FP)
                - Recall = TP / (TP + FN)
                - F1 = 2 * (P * R) / (P + R)
                - Support = 真实为该类型的样本数

        注意事项:
            - 跳过样本量为 0 的类型
            - y_true_types 中 NORMAL 视为非异常
        """
        if len(y_true_types) != len(y_pred_types):
            raise ValueError("y_true_types and y_pred_types must have the same length")

        # 收集所有出现过的异常类型
        all_types = set()
        for t in y_true_types:
            if t is not None and t != AnomalyType.NORMAL:
                all_types.add(t)
        for t in y_pred_types:
            if t != AnomalyType.NORMAL:
                all_types.add(t)

        per_type_metrics = []

        for anomaly_type in all_types:
            tp = 0
            fp = 0
            fn = 0
            support = 0

            for true_type, pred_type in zip(y_true_types, y_pred_types):
                # 统计真实为该类型的样本数
                if true_type == anomaly_type:
                    support += 1

                # 计算TP/FP/FN
                if pred_type == anomaly_type:
                    if true_type == anomaly_type:
                        tp += 1
                    else:
                        fp += 1
                else:
                    if true_type == anomaly_type:
                        fn += 1

            if support == 0:
                continue  # 跳过没有真实样本的类型

            # 计算指标
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

            per_type_metrics.append(PerAnomalyTypeMetrics(
                anomaly_type=anomaly_type,
                precision=precision,
                recall=recall,
                f1_score=f1_score,
                support=support,
            ))

        # 按support降序排序
        per_type_metrics.sort(key=lambda x: x.support, reverse=True)
        return per_type_metrics

    def generate_report(
        self,
        metrics: EvaluationMetrics,
        per_type_metrics: List[PerAnomalyTypeMetrics],
        detection_results: List[DetectionResult],
        config_summary: dict,
    ) -> dict:
        """
        生成 M2 验证报告。

        输入:
            metrics           (EvaluationMetrics)           - 整体指标
            per_type_metrics  (List[PerAnomalyTypeMetrics]) - 各类型细分指标
            detection_results (List[DetectionResult])       - 检测结果列表
            config_summary    (dict)                        - 配置摘要（用于报告记录）

        输出:
            dict - 完整的报告数据，可序列化为 JSON

        报告结构:
            {
                "report_version": "2.0",
                "generated_at": "2026-04-06T10:30:00Z",
                "config_summary": {...},
                "overall_metrics": {
                    "total_samples": 1000,
                    "tpr": 0.85,
                    "fpr": 0.05,
                    "precision": 0.90,
                    "f1_score": 0.87,
                    "accuracy": 0.92
                },
                "per_anomaly_type_metrics": [...],
                "detection_summary": {
                    "total_anomalies_detected": 50,
                    "anomalies_by_type": {...},
                    "fallback_count": 5,
                    "review_required_count": 10
                }
            }

        注意事项:
            - datetime 字段转换为 ISO 格式字符串
            - 报告写入成员3号闭环验证目录
        """
        # 统计检测摘要
        total_anomalies = sum(1 for res in detection_results if res.is_anomaly)
        fallback_count = sum(1 for res in detection_results if res.fallback)
        review_required_count = sum(1 for res in detection_results if res.review_required)

        # 按异常类型统计
        anomalies_by_type = {}
        for res in detection_results:
            if res.is_anomaly:
                type_str = res.anomaly_type.value if hasattr(res.anomaly_type, "value") else str(res.anomaly_type)
                anomalies_by_type[type_str] = anomalies_by_type.get(type_str, 0) + 1

        # 转换各类型指标为字典
        per_type_list = []
        for ptm in per_type_metrics:
            per_type_list.append({
                "anomaly_type": ptm.anomaly_type.value if hasattr(ptm.anomaly_type, "value") else str(ptm.anomaly_type),
                "precision": round(ptm.precision, 4),
                "recall": round(ptm.recall, 4),
                "f1_score": round(ptm.f1_score, 4),
                "support": ptm.support,
            })

        # 构建报告
        report = {
            "report_version": "2.0",
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "config_summary": config_summary,
            "overall_metrics": {
                "total_samples": metrics.total_samples,
                "true_positives": metrics.true_positives,
                "false_positives": metrics.false_positives,
                "true_negatives": metrics.true_negatives,
                "false_negatives": metrics.false_negatives,
                "tpr": round(metrics.tpr, 4),
                "fpr": round(metrics.fpr, 4),
                "precision": round(metrics.precision, 4),
                "f1_score": round(metrics.f1_score, 4),
                "accuracy": round(metrics.accuracy, 4),
            },
            "per_anomaly_type_metrics": per_type_list,
            "detection_summary": {
                "total_detections": len(detection_results),
                "total_anomalies_detected": total_anomalies,
                "anomalies_by_type": anomalies_by_type,
                "fallback_count": fallback_count,
                "review_required_count": review_required_count,
            }
        }

        return report
