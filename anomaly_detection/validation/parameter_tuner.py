"""
参数调优器
=========
通过网格搜索寻找最优的检测器参数组合，支撑 M2 验证报告中的调参分析。
"""

import logging
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

from anomaly_detection.interfaces.config import (
    IFusionConfig,
    IZScoreConfig,
)
from anomaly_detection.validation.performance_evaluator import (
    EvaluationMetrics,
    PerformanceEvaluator,
)

logger = logging.getLogger(__name__)


@dataclass
class ParameterGrid:
    """
    参数搜索空间定义。

    字段说明:
        window_sizes     (List[int])   - Z-Score 窗口大小搜索空间
        z_thresholds     (List[float]) - Z-Score 阈值搜索空间
        conflict_weights (List[Tuple[float, float]]) - 冲突权重搜索空间 (z_weight, v_weight)
        min_confidences  (List[float]) - 最低置信度阈值搜索空间
    """
    window_sizes: List[int]
    z_thresholds: List[float]
    conflict_weights: List[Tuple[float, float]]
    min_confidences: List[float]


@dataclass
class TuningResult:
    """
    参数调优结果。

    字段说明:
        best_params    (dict)             - 最优参数组合
        best_metrics   (EvaluationMetrics) - 最优参数对应的指标
        all_results    (List[dict])        - 所有参数组合的结果列表
        objective      (str)               - 优化目标（如 "f1_score"、"tpr"）
    """
    best_params: dict
    best_metrics: EvaluationMetrics
    all_results: List[dict]
    objective: str


class ParameterTuner:
    """
    网格搜索参数调优器。

    描述:
        通过网格搜索（Grid Search）寻找最优的检测器参数组合，
        支撑 M2 验证报告中的调参分析。

    优化目标:
        - 默认优化 F1 分数（平衡 Precision 和 Recall）
        - 也可选择优化 TPR（召回率）或最小化 FPR（误判率）

    搜索空间:
        - window_size: [15, 30, 60, 120] 分钟
        - z_threshold: [2.0, 2.5, 3.0, 3.5]
        - conflict_weight_z: [0.5, 0.6, 0.7, 0.8]
        - min_confidence: [0.5, 0.6, 0.7]

    注意事项:
        - 网格搜索计算量较大，建议在验证集上进行
        - 参数组合数 = len(window_sizes) * len(z_thresholds) * ...
        - 使用交叉验证获得更稳健的结果
    """

    def __init__(
        self,
        evaluator: PerformanceEvaluator,
        objective: str = "f1_score",
    ):
        self._evaluator = evaluator
        self._objective = objective
        self._validate_objective(objective)

    def grid_search(
        self,
        param_grid: ParameterGrid,
        train_data: pd.DataFrame,
        val_data: pd.DataFrame,
        ground_truth_train: pd.DataFrame,
        ground_truth_val: pd.DataFrame,
        create_detector_fn: Callable[[dict], object],
    ) -> TuningResult:
        """
        执行网格搜索参数调优。

        输入:
            param_grid           (ParameterGrid) - 参数搜索空间定义
            train_data           (pd.DataFrame)   - 训练集数据
            val_data             (pd.DataFrame)   - 验证集数据
            ground_truth_train   (pd.DataFrame)   - 训练集基准标签
            ground_truth_val     (pd.DataFrame)   - 验证集基准标签
            create_detector_fn   (Callable)       - 创建检测器的函数，签名: create_detector_fn(params) -> detector

        输出:
            TuningResult - 调优结果，包含最优参数和所有组合的指标

        算法步骤:
            1. 生成所有参数组合（笛卡尔积）
            2. 对每组参数:
               a. 调用 create_detector_fn 创建检测器
               b. 在 train_data 上训练（如需要）
               c. 在 val_data 上执行检测
               d. 用 evaluator 评估性能
               e. 记录参数和指标
            3. 根据优化目标选择最优参数组合
            4. 返回 TuningResult

        注意事项:
            - 训练集用于训练（如需要），验证集用于选择最优参数
            - create_detector_fn 必须接受参数字典并返回可调用的检测器
            - 参数组合数量可能很大，注意计算时间
        """
        # 生成所有参数组合
        param_combinations = self._generate_param_combinations(param_grid)
        total_combinations = len(param_combinations)
        logger.info(f"Starting grid search with {total_combinations} parameter combinations")

        all_results = []

        for i, params in enumerate(param_combinations):
            try:
                logger.info(f"Processing combination {i + 1}/{total_combinations}: {params}")

                # 创建检测器
                detector = create_detector_fn(params)

                # 在验证集上执行检测
                detection_results = []
                # 按market_id分组处理
                for market_id, group_df in val_data.groupby("market_id"):
                    group_df = group_df.sort_values("timestamp").reset_index(drop=True)
                    result = detector.detect(group_df)
                    detection_results.append(result)

                # 评估性能
                metrics, per_type_metrics = self._evaluator.evaluate(
                    detection_results=detection_results,
                    ground_truth=ground_truth_val
                )

                # 记录结果
                result_entry = {
                    "params": params,
                    "metrics": metrics,
                    "per_type_metrics": per_type_metrics,
                }
                all_results.append(result_entry)

                logger.info(f"Combination {i + 1} completed, {self._objective}: {getattr(metrics, self._objective):.4f}")

            except Exception as e:
                logger.error(f"Error processing parameter combination {params}: {e}", exc_info=True)
                continue

        if not all_results:
            raise RuntimeError("No valid parameter combinations completed successfully")

        # 选择最优参数
        best_params, best_metrics = self._select_best_params(all_results)

        logger.info(f"Grid search completed. Best {self._objective}: {getattr(best_metrics, self._objective):.4f}")
        logger.info(f"Best parameters: {best_params}")

        # 转换所有结果为可序列化格式
        serializable_results = []
        for res in all_results:
            serializable_results.append({
                "params": res["params"],
                "metrics": {
                    "total_samples": res["metrics"].total_samples,
                    "tpr": res["metrics"].tpr,
                    "fpr": res["metrics"].fpr,
                    "precision": res["metrics"].precision,
                    "f1_score": res["metrics"].f1_score,
                    "accuracy": res["metrics"].accuracy,
                }
            })

        return TuningResult(
            best_params=best_params,
            best_metrics=best_metrics,
            all_results=serializable_results,
            objective=self._objective,
        )

    def _generate_param_combinations(self, param_grid: ParameterGrid) -> List[dict]:
        """
        生成所有参数组合。

        输入:
            param_grid (ParameterGrid) - 参数搜索空间

        输出:
            List[dict] - 所有参数组合的列表

        算法:
            使用 itertools.product 计算笛卡尔积：
            [
                {"window_size": 15, "z_threshold": 2.0, ...},
                {"window_size": 15, "z_threshold": 2.5, ...},
                ...
            ]

        注意事项:
            - conflict_weights 是 (z_weight, v_weight) 元组
            - 确保 z_weight + v_weight = 1.0
        """
        combinations = []

        # 使用笛卡尔积生成所有组合
        for window_size, z_threshold, (z_weight, v_weight), min_confidence in product(
            param_grid.window_sizes,
            param_grid.z_thresholds,
            param_grid.conflict_weights,
            param_grid.min_confidences,
        ):
            # 验证权重和为1
            if abs(z_weight + v_weight - 1.0) > 1e-6:
                logger.warning(f"Skipping invalid weight combination: z_weight={z_weight}, v_weight={v_weight}, sum != 1.0")
                continue

            combinations.append({
                "window_size": window_size,
                "z_threshold": z_threshold,
                "conflict_weight_z": z_weight,
                "conflict_weight_v": v_weight,
                "min_confidence": min_confidence,
            })

        return combinations

    def _select_best_params(
        self,
        all_results: List[dict],
    ) -> Tuple[dict, EvaluationMetrics]:
        """
        根据优化目标选择最优参数组合。

        输入:
            all_results (List[dict]) - 所有参数组合的结果列表

        输出:
            Tuple[dict, EvaluationMetrics] - (最优参数, 对应指标)

        优化目标:
            - "f1_score": 最大化 F1 分数
            - "tpr": 最大化 TPR（召回率）
            - "fpr": 最小化 FPR（误判率）
            - "precision": 最大化精确率

        注意事项:
            - 若多个组合指标相同，选择参数最简单的（如 window_size 最小）
        """
        if not all_results:
            raise ValueError("No results to select from")

        # 排序函数
        def sort_key(result):
            metrics = result["metrics"]
            objective_value = getattr(metrics, self._objective)

            # 对于fpr，需要最小化，所以取负值
            if self._objective == "fpr":
                objective_value = -objective_value

            # 次要排序键：优先选择小的window_size，然后小的z_threshold，然后高的z_weight
            params = result["params"]
            return (
                objective_value,
                -params["window_size"],  # 越小越好
                -params["z_threshold"],  # 越小越好
                params["conflict_weight_z"],  # 越大越好（更依赖主检测器）
            )

        # 排序，降序（因为我们要最大化目标值，除了fpr已经取负）
        sorted_results = sorted(all_results, key=sort_key, reverse=True)

        best_result = sorted_results[0]
        return best_result["params"], best_result["metrics"]

    def _validate_objective(self, objective: str) -> None:
        """
        验证优化目标是否有效。

        输入:
            objective (str) - 优化目标名称

        异常:
            ValueError - 目标不在有效列表中

        有效目标:
            "f1_score", "tpr", "fpr", "precision", "accuracy"
        """
        valid_objectives = ["f1_score", "tpr", "fpr", "precision", "accuracy"]
        if objective not in valid_objectives:
            raise ValueError(
                f"Invalid objective: {objective}. Must be one of {valid_objectives}"
            )

    def get_default_param_grid(self) -> ParameterGrid:
        """
        获取默认的参数搜索空间。

        输出:
            ParameterGrid - 默认搜索空间

        默认搜索空间:
            window_sizes: [15, 30, 60, 120]
            z_thresholds: [2.0, 2.5, 3.0, 3.5]
            conflict_weights: [(0.5, 0.5), (0.6, 0.4), (0.7, 0.3), (0.8, 0.2)]
            min_confidences: [0.5, 0.6, 0.7]

        注意事项:
            - 这是相对保守的搜索空间，可根据实际情况调整
            - 组合数 = 4 * 4 * 4 * 3 = 192 种
        """
        return ParameterGrid(
            window_sizes=[15, 30, 60, 120],
            z_thresholds=[2.0, 2.5, 3.0, 3.5],
            conflict_weights=[(0.5, 0.5), (0.6, 0.4), (0.7, 0.3), (0.8, 0.2)],
            min_confidences=[0.5, 0.6, 0.7],
        )
