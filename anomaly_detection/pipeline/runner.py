"""
Pipeline 执行器
==============
联动调度层的核心，实现"监控数据仓库 → 自动执行检测 → 输出结果"的完整流程。
"""

import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd

from anomaly_detection.core.fusion_engine import FusionDecisionEngine
from anomaly_detection.interfaces.config import IPipelineConfig
from anomaly_detection.interfaces.container import DetectorContainer
from anomaly_detection.interfaces.data import IDataLoader, IDataWriter
from anomaly_detection.models.result import DetectionResult
from anomaly_detection.pipeline.watcher import DirectoryWatcher

logger = logging.getLogger(__name__)


class PipelineRunner:
    """
    联动调度执行器。

    描述:
        实现"监控数据仓库 → 自动执行检测 → 输出结果"的完整自动化流程。
        是本模块对外的主要入口，负责协调各组件完成端到端的异常检测。

    构造参数:
        container (DetectorContainer) - 依赖注入容器
        config (IPipelineConfig) - Pipeline 配置

    核心流程:
        1. 启动 DirectoryWatcher 监控成员1号数据仓库
        2. 新文件到达 → DataLoader 加载数据
        3. FusionDecisionEngine 执行检测
        4. DataWriter 写入结果到成员4号目录
        5. 失败时自动重试（最多 max_retry 次）

    对外接口:
        start() - 启动自动监控流程
        run_once() - 手动执行一次检测（处理现有文件）
        stop() - 停止监控
    """

    def __init__(self, container: DetectorContainer, config: IPipelineConfig):
        self._container = container
        self._config = config
        self._fusion_engine = FusionDecisionEngine(container, container.fusion_config)
        self._data_loader: IDataLoader = container.data_loader
        self._data_writer: IDataWriter = container.data_writer
        self._watcher: Optional[DirectoryWatcher] = None
        self._watcher_thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        """
        启动自动监控流程。

        功能:
            1. 创建 DirectoryWatcher 实例
            2. 在单独线程中启动 watcher
            3. 注册 _on_new_data_file 作为回调
            4. 记录启动日志

        注意事项:
            - 非阻塞调用，立即返回
            - 监控在后台线程中运行
            - 调用 stop() 可停止监控
        """
        if self._running:
            logger.warning("Pipeline is already running")
            return

        input_dir = Path(self._config.data_input_dir)
        self._watcher = DirectoryWatcher(
            watch_dir=input_dir,
            watch_interval=self._config.watch_interval_sec,
        )

        self._watcher_thread = threading.Thread(
            target=self._watcher.start,
            args=(self._on_new_data_file,),
            daemon=True,
            name="directory-watcher"
        )

        self._running = True
        self._watcher_thread.start()
        logger.info(f"Pipeline runner started, watching directory: {input_dir}")

    def stop(self) -> None:
        """
        停止自动监控流程。

        功能:
            1. 调用 watcher.stop()
            2. 等待 watcher 线程结束
            3. 记录停止日志

        注意事项:
            - 当前正在处理的文件会继续完成
            - 阻塞直到 watcher 线程退出
        """
        if not self._running:
            logger.warning("Pipeline is not running")
            return

        if self._watcher:
            self._watcher.stop()

        if self._watcher_thread and self._watcher_thread.is_alive():
            self._watcher_thread.join(timeout=30)

        self._running = False
        logger.info("Pipeline runner stopped")

    def run_once(self, input_path: Optional[Path] = None) -> List[DetectionResult]:
        """
        手动执行一次检测。

        输入:
            input_path (Path | None) - 输入文件或目录路径，None 时使用配置的 data_input_dir

        输出:
            List[DetectionResult] - 检测结果列表

        功能:
            1. 确定输入路径（参数或配置）
            2. DataLoader 加载数据
            3. FusionDecisionEngine 执行检测
            4. DataWriter 写入结果
            5. 返回检测结果列表

        注意事项:
            - 阻塞调用，直到检测完成
            - 输入路径可以是单个文件或目录
            - 异常时抛出，不自动重试
        """
        if input_path is None:
            input_path = Path(self._config.data_input_dir)

        logger.info(f"Running one-time detection on: {input_path}")

        # 加载数据
        if input_path.is_file():
            df = self._data_loader.load(input_path)
        elif input_path.is_dir():
            df = self._data_loader.load_directory(input_path)
        else:
            raise ValueError(f"Input path does not exist: {input_path}")

        if df.empty:
            logger.warning("No data loaded, skipping detection")
            return []

        # 按 market_id 分组
        all_results = []
        for market_id, group_df in df.groupby("market_id"):
            group_df = group_df.sort_values("timestamp").reset_index(drop=True)
            logger.info(f"Processing market {market_id}, data points: {len(group_df)}")

            # 执行检测
            result = self._fusion_engine.detect(group_df)
            all_results.append(result)

        # 写入结果
        if all_results:
            output_dir = Path(self._config.data_output_dir)
            self._data_writer.write_results(
                results=all_results,
                output_path=output_dir,
                fmt=self._config.output_format
            )
            logger.info(f"Detection completed, {len(all_results)} results written to {output_dir}")

        return all_results

    def _on_new_data_file(self, file_path: Path) -> None:
        """
        新数据文件到达时的回调函数。

        输入:
            file_path (Path) - 新到达的数据文件路径

        功能:
            1. 记录新文件到达日志
            2. 尝试处理，最多重试 max_retry 次
            3. 每次重试间隔 5 秒
            4. 成功时记录结果数量
            5. 失败时记录错误日志，继续监控

        重试策略:
            - 第 1 次失败 → 等待 5 秒 → 重试
            - 第 2 次失败 → 等待 10 秒 → 重试
            - 第 3 次失败 → 放弃，记录错误

        注意事项:
            - 在 watcher 线程中执行
            - 异常不会中断监控循环
        """
        max_retries = self._config.max_retry
        retry_count = 0
        last_error = None

        while retry_count <= max_retries:
            try:
                logger.info(f"Processing file {file_path}, attempt {retry_count + 1}/{max_retries + 1}")
                results = self._process_file(file_path)
                logger.info(f"Successfully processed {file_path}, {len(results)} results generated")
                return
            except Exception as e:
                last_error = e
                retry_count += 1
                if retry_count <= max_retries:
                    wait_time = retry_count * 5  # 5, 10, 15... 秒
                    logger.warning(f"Failed to process {file_path}, retrying in {wait_time}s: {e}")
                    import time
                    time.sleep(wait_time)

        # 所有重试都失败
        logger.error(f"Failed to process {file_path} after {max_retries + 1} attempts: {last_error}", exc_info=True)

    def _process_file(self, file_path: Path) -> List[DetectionResult]:
        """
        处理单个数据文件。

        输入:
            file_path (Path) - 数据文件路径

        输出:
            List[DetectionResult] - 检测结果列表

        功能:
            1. DataLoader.load() 加载文件
            2. 按 market_id 分组数据
            3. 对每个市场分组调用 _fusion_engine.detect()
            4. 收集所有 DetectionResult
            5. DataWriter.write_results() 写入结果
            6. 返回结果列表

        注意事项:
            - 按 market_id 分组是因为不同市场的检测应该独立
            - 每个市场单独生成一个 DetectionResult
        """
        # 加载文件
        df = self._data_loader.load(file_path)
        if df.empty:
            logger.warning(f"File {file_path} contains no data")
            return []

        # 按 market_id 分组
        all_results = []
        for market_id, group_df in df.groupby("market_id"):
            group_df = group_df.sort_values("timestamp").reset_index(drop=True)
            logger.debug(f"Processing market {market_id}, data points: {len(group_df)}")

            # 执行检测
            result = self._fusion_engine.detect(group_df)
            all_results.append(result)

        # 写入结果
        if all_results:
            output_dir = Path(self._config.data_output_dir)
            self._data_writer.write_results(
                results=all_results,
                output_path=output_dir,
                fmt=self._config.output_format
            )

        return all_results

    def _generate_output_filename(self, results: List[DetectionResult]) -> str:
        """
        生成输出文件名。

        输入:
            results (List[DetectionResult]) - 检测结果列表

        输出:
            str - 输出文件名

        命名规范:
            detection_results_{date}_{market}.{format}
            例如: detection_results_20260406_POLY_001.parquet

        注意事项:
            - 若包含多个市场，market 部分设为 "multi"
            - date 格式: YYYYMMDD
        """
        raise NotImplementedError
