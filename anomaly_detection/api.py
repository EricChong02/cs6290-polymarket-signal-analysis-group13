"""
对外 API 接口
============
异常检测模块对外暴露的简洁 API，供其他模块或成员调用。
"""

import logging
from pathlib import Path
from typing import List, Optional

import pandas as pd

from anomaly_detection.interfaces.container import DetectorContainer
from anomaly_detection.models.result import DetectionResult
from anomaly_detection.pipeline.runner import PipelineRunner

logger = logging.getLogger(__name__)


def create_detector_container(config_path: Optional[str] = None) -> DetectorContainer:
    """
    创建依赖注入容器（工厂函数）。

    输入:
        config_path (str | None) - 配置文件路径，None 时使用默认路径

    输出:
        DetectorContainer - 完整初始化的依赖注入容器

    功能:
        1. 加载 detector.yaml 配置
        2. 创建所有配置接口实现
        3. 创建 DataLoader 和 DataWriter
        4. 创建三个检测器
        5. 返回完整的 DetectorContainer

    注意事项:
        - 这是对外的主要工厂函数
        - 配置文件不存在时使用默认配置
    """
    if config_path is None:
        # 使用默认配置路径
        config_path = Path(__file__).parent.parent / "config" / "detector.yaml"

    # 如果配置文件不存在，使用内置默认配置直接构建
    config_path_obj = Path(config_path)
    if not config_path_obj.exists():
        logger.warning(f"Config file not found at {config_path}, using built-in defaults")
        # 使用默认配置值直接构建
        from anomaly_detection.config.loader import (
            ZScoreConfigImpl, VolumeConfigImpl, ThresholdConfigImpl,
            FusionConfigImpl, PipelineConfigImpl
        )
        from anomaly_detection.config.data_impl import CsvParquetDataLoader, CsvParquetDataWriter

        return DetectorContainer(
            zscore_config=ZScoreConfigImpl(),
            volume_config=VolumeConfigImpl(),
            threshold_config=ThresholdConfigImpl(),
            fusion_config=FusionConfigImpl(),
            pipeline_config=PipelineConfigImpl(),
            data_loader=CsvParquetDataLoader(),
            data_writer=CsvParquetDataWriter(),
        )

    return DetectorContainer.from_yaml(str(config_path))


def detect_anomalies(
    df: pd.DataFrame,
    container: Optional[DetectorContainer] = None,
    config_path: Optional[str] = None,
) -> List[DetectionResult]:
    """
    执行异常检测（单次调用，简化 API）。

    输入:
        df           (pd.DataFrame)        - 标准化市场数据
        container    (DetectorContainer | None) - 可选的容器实例
        config_path  (str | None)          - 配置文件路径

    输出:
        List[DetectionResult] - 检测结果列表

    功能:
        1. 若 container 为 None，调用 create_detector_container() 创建
        2. 创建 FusionDecisionEngine
        3. 调用 engine.detect(df)
        4. 返回检测结果

    注意事项:
        - 这是最简单的对外 API，适合单次检测
        - 若需要多次检测，建议复用 container
    """
    if container is None:
        container = create_detector_container(config_path)

    from anomaly_detection.core.fusion_engine import FusionDecisionEngine
    engine = FusionDecisionEngine(container, container.fusion_config)

    # 按market_id分组处理
    results = []
    for market_id, group_df in df.groupby("market_id"):
        group_df = group_df.sort_values("timestamp").reset_index(drop=True)
        result = engine.detect(group_df)
        results.append(result)

    return results


def start_pipeline(
    config_path: Optional[str] = None,
    background: bool = True,
) -> PipelineRunner:
    """
    启动联动监控 Pipeline。

    输入:
        config_path (str | None) - 配置文件路径
        background  (bool)        - 是否在后台线程运行，默认 True

    输出:
        PipelineRunner - 启动后的 PipelineRunner 实例

    功能:
        1. 创建 DetectorContainer
        2. 创建 PipelineRunner
        3. 调用 runner.start()
        4. 返回 runner 实例（可调用 stop() 停止）

    注意事项:
        - background=True 时非阻塞，立即返回
        - background=False 时阻塞，直到被中断
    """
    container = create_detector_container(config_path)
    runner = PipelineRunner(container, container.pipeline_config)

    if background:
        # 已经在内部线程运行
        runner.start()
    else:
        # 阻塞运行
        import threading
        stop_event = threading.Event()
        try:
            runner.start()
            stop_event.wait()  # 等待中断信号
        except KeyboardInterrupt:
            logger.info("Received interrupt, stopping pipeline...")
        finally:
            runner.stop()

    return runner


def run_pipeline_once(
    input_path: Optional[Path] = None,
    config_path: Optional[str] = None,
) -> List[DetectionResult]:
    """
    手动执行一次 Pipeline 检测。

    输入:
        input_path  (Path | None) - 输入文件/目录路径，None 时使用配置
        config_path (str | None)  - 配置文件路径

    输出:
        List[DetectionResult] - 检测结果列表

    功能:
        1. 创建 DetectorContainer
        2. 创建 PipelineRunner
        3. 调用 runner.run_once(input_path)
        4. 返回检测结果

    注意事项:
        - 阻塞调用，直到检测完成
        - 适合批量处理历史数据
    """
    container = create_detector_container(config_path)
    runner = PipelineRunner(container, container.pipeline_config)
    return runner.run_once(input_path)
