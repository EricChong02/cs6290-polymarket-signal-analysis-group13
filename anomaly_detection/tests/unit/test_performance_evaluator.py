"""
性能评估器单元测试
==================
测试 PerformanceEvaluator 的功能。
目标覆盖率: 100%
"""

import pytest
import pandas as pd
from datetime import datetime

from anomaly_detection.validation.performance_evaluator import PerformanceEvaluator
from anomaly_detection.models.enums import AnomalyType
from anomaly_detection.models.result import DetectionResult


class TestPerformanceEvaluator:
    """PerformanceEvaluator 测试用例类。"""

    @pytest.fixture
    def evaluator(self):
        """提供测试用的性能评估器实例。"""
        return PerformanceEvaluator()

    @pytest.fixture
    def sample_detection_results(self):
        """提供测试用的检测结果列表。"""
        base_time = datetime(2026, 4, 6, 10, 0)
        return [
            # TP: 预测异常，实际异常 (row 0)
            DetectionResult(
                market_id="POLY_001",
                timestamp=base_time,
                is_anomaly=True,
                anomaly_type=AnomalyType.WASH_TRADING,
                confidence=0.8,
            ),
            # FP: 预测异常，实际正常 (row 1)
            DetectionResult(
                market_id="POLY_001",
                timestamp=datetime(2026, 4, 6, 10, 1),  # 不同的时间戳
                is_anomaly=True,
                anomaly_type=AnomalyType.WASH_TRADING,
                confidence=0.7,
            ),
            # TN: 预测正常，实际正常 (row 2)
            DetectionResult(
                market_id="POLY_001",
                timestamp=datetime(2026, 4, 6, 10, 2),  # 不同的时间戳
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.9,
            ),
            # FN: 预测正常，实际异常 (row 3)
            DetectionResult(
                market_id="POLY_001",
                timestamp=datetime(2026, 4, 6, 10, 3),  # 不同的时间戳
                is_anomaly=False,
                anomaly_type=AnomalyType.NORMAL,
                confidence=0.6,
            ),
        ]

    @pytest.fixture
    def sample_ground_truth(self):
        """提供测试用的基准标签。"""
        base_time = datetime(2026, 4, 6, 10, 0)
        return pd.DataFrame({
            "market_id": ["POLY_001"] * 4,
            "timestamp": [
                base_time,
                datetime(2026, 4, 6, 10, 1),
                datetime(2026, 4, 6, 10, 2),
                datetime(2026, 4, 6, 10, 3),
            ],
            "is_anomaly": [True, False, False, True],
            "anomaly_type": ["wash_trading", "normal", "normal", "volume_price_divergence"],
        })

    def test_compute_metrics(self, evaluator):
        """测试二分类指标计算。"""
        y_true = [True, True, False, False, True]
        y_pred = [True, False, False, True, True]

        metrics = evaluator._compute_metrics(y_true, y_pred)

        # TP=2, FN=1, FP=1, TN=1
        assert metrics.true_positives == 2
        assert metrics.false_negatives == 1
        assert metrics.false_positives == 1
        assert metrics.true_negatives == 1
        assert metrics.total_samples == 5

        # TPR = 2/(2+1) = 0.666...
        assert abs(metrics.tpr - 2/3) < 0.001
        # FPR = 1/(1+1) = 0.5
        assert abs(metrics.fpr - 0.5) < 0.001
        # Precision = 2/(2+1) = 0.666...
        assert abs(metrics.precision - 2/3) < 0.001
        # F1 = 2 * (0.666 * 0.666) / (0.666 + 0.666) = 0.666...
        assert abs(metrics.f1_score - 2/3) < 0.001
        # Accuracy = (2+1)/5 = 0.6
        assert abs(metrics.accuracy - 0.6) < 0.001

    def test_compute_metrics_edge_cases(self, evaluator):
        """测试除零等边界情况。"""
        # 全负样本，全预测负
        metrics1 = evaluator._compute_metrics([False, False], [False, False])
        assert metrics1.tpr == 0.0  # TP=0, FN=0 → 0/0 = 0
        assert metrics1.precision == 0.0  # TP=0, FP=0 → 0/0 = 0

        # 全正样本，全预测正
        metrics2 = evaluator._compute_metrics([True, True], [True, True])
        assert metrics2.tpr == 1.0
        assert metrics2.fpr == 0.0  # FP=0, TN=0 → 0/0 = 0

    def test_compute_per_type_metrics(self, evaluator):
        """测试各类型指标计算。"""
        y_true_types = [
            AnomalyType.WASH_TRADING,
            AnomalyType.WASH_TRADING,
            AnomalyType.VOLUME_PRICE_DIVERGENCE,
            None,
            None
        ]
        y_pred_types = [
            AnomalyType.WASH_TRADING,
            AnomalyType.VOLUME_PRICE_DIVERGENCE,
            AnomalyType.VOLUME_PRICE_DIVERGENCE,
            AnomalyType.WASH_TRADING,
            AnomalyType.NORMAL
        ]

        per_type_metrics = evaluator._compute_per_type_metrics(y_true_types, y_pred_types)

        # 应该有两种类型的指标
        assert len(per_type_metrics) == 2

        # 找到洗盘交易的指标
        wash_metrics = next(m for m in per_type_metrics if m.anomaly_type == AnomalyType.WASH_TRADING)
        # TP=1, FP=1, FN=1
        assert wash_metrics.support == 2
        assert abs(wash_metrics.precision - 0.5) < 0.001  # 1/(1+1)
        assert abs(wash_metrics.recall - 0.5) < 0.001     # 1/(1+1)

        # 找到知情交易的指标
        informed_metrics = next(m for m in per_type_metrics if m.anomaly_type == AnomalyType.VOLUME_PRICE_DIVERGENCE)
        # TP=1, FP=1, FN=0
        assert informed_metrics.support == 1
        assert abs(informed_metrics.precision - 0.5) < 0.001  # 1/(1+1)
        assert abs(informed_metrics.recall - 1.0) < 0.001     # 1/(1+0)

    def test_evaluate(self, evaluator, sample_detection_results, sample_ground_truth):
        """测试完整评估流程。"""
        overall_metrics, per_type_metrics = evaluator.evaluate(
            detection_results=sample_detection_results,
            ground_truth=sample_ground_truth
        )

        # 4个样本，TP=1, FP=1, TN=1, FN=1
        assert overall_metrics.total_samples == 4
        assert overall_metrics.true_positives == 1
        assert overall_metrics.false_positives == 1
        assert overall_metrics.true_negatives == 1
        assert overall_metrics.false_negatives == 1

    def test_generate_report(self, evaluator):
        """测试验证报告生成。"""
        from anomaly_detection.validation.performance_evaluator import EvaluationMetrics, PerAnomalyTypeMetrics

        metrics = EvaluationMetrics(
            total_samples=1000,
            true_positives=85,
            false_positives=5,
            true_negatives=900,
            false_negatives=10,
            tpr=0.895,
            fpr=0.0055,
            precision=0.944,
            f1_score=0.919,
            accuracy=0.985,
        )

        per_type_metrics = [
            PerAnomalyTypeMetrics(
                anomaly_type=AnomalyType.WASH_TRADING,
                precision=0.95,
                recall=0.90,
                f1_score=0.92,
                support=50,
            ),
            PerAnomalyTypeMetrics(
                anomaly_type=AnomalyType.VOLUME_PRICE_DIVERGENCE,
                precision=0.90,
                recall=0.85,
                f1_score=0.87,
                support=40,
            )
        ]

        detection_results = []  # 简化测试

        report = evaluator.generate_report(
            metrics=metrics,
            per_type_metrics=per_type_metrics,
            detection_results=detection_results,
            config_summary={"window_size": 30, "z_threshold": 2.5}
        )

        assert report["report_version"] == "2.0"
        assert "generated_at" in report
        assert report["overall_metrics"]["total_samples"] == 1000
        assert len(report["per_anomaly_type_metrics"]) == 2
        assert report["config_summary"]["window_size"] == 30

    # ========== Negative Tests: Exception and Error Handling ==========

    def test_empty_detection_results_raises_error(self, evaluator):
        """测试空检测结果列表抛出 ValueError。"""
        empty_results = []
        ground_truth = pd.DataFrame({
            "market_id": ["POLY_001"],
            "timestamp": [datetime(2026, 4, 6, 10, 0)],
            "is_anomaly": [True],
        })

        with pytest.raises(ValueError, match="No detection results provided"):
            evaluator.evaluate(empty_results, ground_truth)

    def test_ground_truth_missing_required_column(self, evaluator, sample_detection_results):
        """测试 ground_truth 缺少必要列时抛出 ValueError。"""
        # 缺少 is_anomaly 列
        gt_missing_column = pd.DataFrame({
            "market_id": ["POLY_001"],
            "timestamp": [datetime(2026, 4, 6, 10, 0)],
        })

        with pytest.raises(ValueError, match="Ground truth missing required column: is_anomaly"):
            evaluator.evaluate(sample_detection_results, gt_missing_column)

    def test_ground_truth_missing_market_id(self, evaluator, sample_detection_results):
        """测试 ground_truth 缺少 market_id 列时抛出 ValueError。"""
        gt_missing_market_id = pd.DataFrame({
            "timestamp": [datetime(2026, 4, 6, 10, 0)],
            "is_anomaly": [True],
        })

        with pytest.raises(ValueError, match="Ground truth missing required column: market_id"):
            evaluator.evaluate(sample_detection_results, gt_missing_market_id)

    def test_ground_truth_missing_timestamp(self, evaluator, sample_detection_results):
        """测试 ground_truth 缺少 timestamp 列时抛出 ValueError。"""
        gt_missing_timestamp = pd.DataFrame({
            "market_id": ["POLY_001"],
            "is_anomaly": [True],
        })

        with pytest.raises(ValueError, match="Ground truth missing required column: timestamp"):
            evaluator.evaluate(sample_detection_results, gt_missing_timestamp)

    def test_no_matching_samples_returns_empty_metrics(self, evaluator, sample_detection_results):
        """测试无匹配样本时返回空指标。"""
        # 使用完全不同的 market_id，导致无匹配
        gt_no_match = pd.DataFrame({
            "market_id": ["DIFFERENT_MARKET"],
            "timestamp": [datetime(2026, 4, 6, 10, 0)],
            "is_anomaly": [True],
        })

        overall_metrics, per_type_metrics = evaluator.evaluate(
            sample_detection_results, gt_no_match
        )

        assert overall_metrics.total_samples == 0
        assert overall_metrics.tpr == 0.0
        assert overall_metrics.fpr == 0.0
        assert per_type_metrics == []

    def test_mismatched_y_true_y_pred_length(self, evaluator):
        """测试 y_true 和 y_pred 长度不一致时抛出 ValueError。"""
        y_true = [True, False]
        y_pred = [True, False, True]

        with pytest.raises(ValueError, match="y_true and y_pred must have the same length"):
            evaluator._compute_metrics(y_true, y_pred)

    def test_mismatched_type_lists_length(self, evaluator):
        """测试异常类型列表长度不一致时抛出 ValueError。"""
        y_true_types = [AnomalyType.WASH_TRADING, AnomalyType.VOLUME_PRICE_DIVERGENCE]
        y_pred_types = [AnomalyType.WASH_TRADING]

        with pytest.raises(ValueError, match="y_true_types and y_pred_types must have the same length"):
            evaluator._compute_per_type_metrics(y_true_types, y_pred_types)
