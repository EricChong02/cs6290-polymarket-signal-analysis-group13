"""
目录监控器
=========
监控成员1号数据仓库目录，检测新文件到达，自动触发检测流程。
"""

import logging
import time
from pathlib import Path
from typing import Callable, Optional, Set

logger = logging.getLogger(__name__)


class DirectoryWatcher:
    """
    数据目录监控器。

    描述:
        监控成员1号数据仓库目录，定期扫描新文件到达，
        当检测到新的 CSV/Parquet 文件时，触发回调函数执行检测。

    构造参数:
        watch_dir (Path) - 要监控的目录路径
        watch_interval (int) - 轮询间隔（秒），默认 60
        file_extensions (list[str]) - 要监控的文件扩展名列表，默认 [".csv", ".parquet"]

    核心功能:
        1. 启动时扫描目录，记录已存在的文件
        2. 定期扫描，对比文件列表发现新文件
        3. 对新文件调用 on_new_file 回调
        4. 支持优雅停止

    注意事项:
        - 仅监控文件创建，不监控文件修改或删除
        - 文件创建后延迟 5 秒再触发回调（确保写入完成）
        - 已处理的文件记录在内存中，重启后会重新处理
    """

    def __init__(
        self,
        watch_dir: Path,
        watch_interval: int = 60,
        file_extensions: Optional[list[str]] = None,
    ):
        self._watch_dir = watch_dir
        self._watch_interval = max(watch_interval, 10)  # 最小 10 秒
        self._file_extensions = file_extensions or [".csv", ".parquet"]
        self._processed_files: Set[Path] = set()
        self._running = False
        self._on_new_file: Optional[Callable[[Path], None]] = None

    def start(self, on_new_file: Callable[[Path], None]) -> None:
        """
        启动目录监控。

        输入:
            on_new_file (Callable[[Path], None]) - 新文件到达时的回调函数

        功能:
            1. 验证监控目录存在且可读
            2. 扫描初始文件列表，记录到 _processed_files
            3. 设置 _on_new_file 回调
            4. 进入监控循环：
               - 每隔 _watch_interval 秒扫描一次
               - 发现新文件 → 延迟 5 秒 → 调用回调
               - 更新 _processed_files
            5. 捕获 _on_new_file 中的异常，记录日志后继续监控

        注意事项:
            - 阻塞调用，需在单独线程中运行
            - 延迟 5 秒是为了确保文件写入完成
            - 回调函数中的异常不会中断监控循环
        """
        if not self._watch_dir.exists() or not self._watch_dir.is_dir():
            raise ValueError(f"Watch directory does not exist or is not a directory: {self._watch_dir}")

        self._on_new_file = on_new_file
        self._running = True

        # 初始扫描，记录已存在的文件
        self._processed_files = self._scan_directory()
        logger.info(f"Started watching directory: {self._watch_dir}, initial files: {len(self._processed_files)}")

        while self._running:
            try:
                # 扫描当前目录
                current_files = self._scan_directory()
                # 发现新文件
                new_files = current_files - self._processed_files

                for file_path in new_files:
                    logger.info(f"New file detected: {file_path}")
                    # 等待文件写入完成
                    if self._wait_for_file_write_complete(file_path):
                        try:
                            # 调用回调
                            self._on_new_file(file_path)
                        except Exception as e:
                            logger.error(f"Error processing new file {file_path}: {e}", exc_info=True)
                    else:
                        logger.warning(f"Timeout waiting for file {file_path} to stabilize, skipping")

                # 更新已处理文件集合
                self._processed_files.update(new_files)

                # 等待下一次扫描
                time.sleep(self._watch_interval)

            except Exception as e:
                logger.error(f"Error in directory watcher loop: {e}", exc_info=True)
                time.sleep(self._watch_interval)

        logger.info("Directory watcher stopped")

    def stop(self) -> None:
        """
        停止目录监控。

        功能:
            设置 _running = False，让监控循环在下一次迭代时退出。

        注意事项:
            - 非阻塞调用，立即返回
            - 当前正在执行的回调会继续完成
        """
        self._running = False
        logger.info("Stopping directory watcher...")

    def _scan_directory(self) -> Set[Path]:
        """
        扫描目录，返回所有匹配扩展名的文件。

        输出:
            Set[Path] - 匹配的文件路径集合

        功能:
            1. 遍历 _watch_dir 下的所有文件
            2. 过滤出扩展名在 _file_extensions 中的文件
            3. 返回文件的绝对路径集合

        注意事项:
            - 不递归子目录
            - 跳过隐藏文件（以 . 开头）
        """
        files = set()
        for file_path in self._watch_dir.iterdir():
            if file_path.is_file() and not file_path.name.startswith("."):
                if file_path.suffix.lower() in self._file_extensions:
                    files.add(file_path.resolve())
        return files

    def _wait_for_file_write_complete(self, file_path: Path, timeout: float = 30.0) -> bool:
        """
        等待文件写入完成。

        输入:
            file_path (Path) - 文件路径
            timeout (float) - 超时时间（秒）

        输出:
            bool - 文件稳定返回 True，超时返回 False

        功能:
            通过检查文件大小是否稳定来判断写入是否完成：
            1. 记录初始文件大小
            2. 等待 2 秒
            3. 检查文件大小是否变化
            4. 重复直到稳定或超时

        注意事项:
            - 这是启发式方法，不能 100% 保证写入完成
            - 主要用于防范文件还在写入就开始处理的情况
        """
        start_time = time.time()
        last_size = -1

        while time.time() - start_time < timeout:
            try:
                current_size = file_path.stat().st_size
                if current_size == last_size:
                    # 文件大小稳定，认为写入完成
                    return True
                last_size = current_size
                time.sleep(2)
            except Exception as e:
                logger.warning(f"Error checking file size for {file_path}: {e}")
                time.sleep(1)

        logger.warning(f"Timeout waiting for file {file_path} to stabilize after {timeout} seconds")
        return False
