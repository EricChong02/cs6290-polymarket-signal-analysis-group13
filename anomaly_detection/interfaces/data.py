"""
数据接口定义
============
定义数据加载和数据写入的抽象接口。
DataLoader 只读取成员1号已清洗的标准化数据，不做任何预处理。
DataWriter 将检测结果写入成员4号指定目录。
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List

import pandas as pd

from anomaly_detection.models.result import DetectionResult


class IDataLoader(ABC):
    """
    数据加载器接口。

    描述:
        负责从成员1号数据仓库加载已清洗的标准化市场数据。
        只做数据读取和基本字段校验，不做任何数据清洗或预处理。

    方法:
        load(file_path) -> pd.DataFrame
            加载单个数据文件。

        load_directory(dir_path) -> pd.DataFrame
            加载目录下所有数据文件并合并。

        validate_schema(df) -> bool
            校验 DataFrame 是否包含必需的8个核心字段。

    注意事项:
        - 支持 CSV 和 Parquet 两种格式
        - 字段缺失时应输出警告日志而非直接崩溃
        - 不修改原始文件，只读操作
        - 必需字段 (Milestone 1 8核心字段): market_id, timestamp, yes_price,
                    no_price, 24h_volume, liquidity, category, odds_change
    """

    @abstractmethod
    def load(self, file_path: Path) -> pd.DataFrame:
        """
        加载单个数据文件。

        输入:
            file_path (Path) - 数据文件路径（CSV 或 Parquet）

        输出:
            pd.DataFrame - 包含标准化市场数据的 DataFrame

        功能:
            1. 根据文件扩展名选择 CSV 或 Parquet 读取方式
            2. 调用 validate_schema() 校验字段完整性
            3. 将 timestamp 列转换为 datetime 类型
            4. 返回加载后的 DataFrame

        注意事项:
            - 文件不存在时抛出 FileNotFoundError
            - 格式不支持时抛出 ValueError
            - 字段缺失时记录警告但仍返回可用数据
        """
        ...

    @abstractmethod
    def load_directory(self, dir_path: Path) -> pd.DataFrame:
        """
        加载目录下所有数据文件并合并。

        输入:
            dir_path (Path) - 数据目录路径

        输出:
            pd.DataFrame - 合并后的 DataFrame，按 timestamp 排序

        功能:
            1. 扫描目录下所有 .csv 和 .parquet 文件
            2. 逐个调用 load() 加载
            3. 合并所有 DataFrame 并按 timestamp 升序排序
            4. 去除重复行（基于 market_id + timestamp）

        注意事项:
            - 目录为空时返回空 DataFrame
            - 跳过无法加载的文件并记录错误日志
        """
        ...

    @abstractmethod
    def validate_schema(self, df: pd.DataFrame) -> bool:
        """
        校验 DataFrame 是否包含必需字段。

        输入:
            df (pd.DataFrame) - 待校验的数据

        输出:
            bool - 所有必需字段均存在返回 True，否则 False

        功能:
            检查 DataFrame 是否包含成员1号数据契约中定义的8个核心字段:
            market_id, timestamp, yes_price, no_price, 24h_volume,
            liquidity, category, odds_change

        注意事项:
            - 字段缺失时记录具体缺失字段名到日志
            - 不检查数据类型，只检查列名存在性
        """
        ...


class IDataWriter(ABC):
    """
    数据写入器接口。

    描述:
        负责将检测结果写入成员4号指定输入目录，
        以及将闭环验证报告写入成员3号指定目录。

    方法:
        write_results(results, output_path, format) -> Path
            将检测结果列表写入文件。

        write_report(report_data, output_path) -> Path
            将验证报告写入 JSON 文件。

    注意事项:
        - 输出目录不存在时自动创建
        - 文件命名规范: detection_results_{date}_{market}.{format}
        - 写入失败时抛出 IOError，由 PipelineRunner 处理重试
    """

    @abstractmethod
    def write_results(self, results: List[DetectionResult], output_path: Path, fmt: str = "parquet") -> Path:
        """
        将检测结果写入文件。

        输入:
            results     (List[DetectionResult]) - 检测结果列表
            output_path (Path)                  - 输出目录路径
            fmt         (str)                   - 输出格式，"csv" 或 "parquet"

        输出:
            Path - 写入的文件完整路径

        功能:
            1. 将 DetectionResult 列表转换为 DataFrame
            2. 按文件命名规范生成文件名: detection_results_{date}_{market}.{fmt}
            3. 写入指定格式的文件
            4. 返回写入的文件路径

        注意事项:
            - 输出目录不存在时自动创建（含父目录）
            - 同名文件存在时覆盖写入
        """
        ...

    @abstractmethod
    def write_report(self, report_data: dict, output_path: Path) -> Path:
        """
        将闭环验证报告写入 JSON 文件。

        输入:
            report_data (dict) - 报告数据，包含各威胁类型检出率、FPR、TPR 等
            output_path (Path) - 输出目录路径

        输出:
            Path - 写入的 JSON 文件完整路径

        功能:
            1. 将报告数据序列化为格式化 JSON（indent=2, ensure_ascii=False）
            2. 写入成员3号指定验证目录

        注意事项:
            - JSON 编码使用 UTF-8
            - datetime 对象需转换为 ISO 格式字符串
        """
        ...
