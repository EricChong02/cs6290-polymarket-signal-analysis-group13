"""
数据接口实现
===========
IDataLoader 和 IDataWriter 的具体实现类。
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd

from anomaly_detection.interfaces.data import IDataLoader, IDataWriter
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)

# Milestone 1 标准化数据模型中定义的8个核心字段
REQUIRED_COLUMNS = [
    "market_id",
    "timestamp",
    "yes_price",
    "no_price",
    "24h_volume",
    "liquidity",
    "category",
    "odds_change",
]


class CsvParquetDataLoader(IDataLoader):
    """
    CSV/Parquet 数据加载器实现。

    描述:
        从成员1号数据仓库加载已清洗的标准化数据，
        支持 CSV 和 Parquet 两种格式。
    """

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
        if not file_path.exists():
            raise FileNotFoundError(f"Data file not found: {file_path}")

        suffix = file_path.suffix.lower()
        if suffix == ".csv":
            df = pd.read_csv(file_path)
        elif suffix == ".parquet":
            df = pd.read_parquet(file_path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

        # 转换 timestamp 列
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])

        # 校验 schema
        self.validate_schema(df)
        return df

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
        if not dir_path.exists() or not dir_path.is_dir():
            logger.warning(f"Directory not found: {dir_path}, returning empty DataFrame")
            return pd.DataFrame()

        data_frames = []
        for file_path in dir_path.glob("*"):
            if file_path.suffix.lower() in [".csv", ".parquet"] and not file_path.name.startswith("."):
                try:
                    df = self.load(file_path)
                    data_frames.append(df)
                except Exception as e:
                    logger.error(f"Failed to load file {file_path}: {e}")
                    continue

        if not data_frames:
            return pd.DataFrame()

        # 合并所有数据
        combined_df = pd.concat(data_frames, ignore_index=True)
        # 按时间戳排序
        if "timestamp" in combined_df.columns:
            combined_df = combined_df.sort_values("timestamp").reset_index(drop=True)
        # 去除重复行
        if "market_id" in combined_df.columns and "timestamp" in combined_df.columns:
            combined_df = combined_df.drop_duplicates(
                subset=["market_id", "timestamp"], keep="last"
            )
        return combined_df

    def validate_schema(self, df: pd.DataFrame) -> bool:
        """
        校验 DataFrame 是否包含必需字段。

        输入:
            df (pd.DataFrame) - 待校验的数据

        输出:
            bool - 所有必需字段均存在返回 True，否则 False

        功能:
            检查 DataFrame 是否包含成员1号数据契约中定义的8个核心字段:
            market_id, timestamp, price, volume, liquidity,
            open_interest, bid_ask_spread, trade_count

        注意事项:
            - 字段缺失时记录具体缺失字段名到日志
            - 不检查数据类型，只检查列名存在性
        """
        missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing_columns:
            logger.warning(f"Missing required columns: {missing_columns}")
            return False
        return True


class CsvParquetDataWriter(IDataWriter):
    """
    CSV/Parquet 数据写入器实现。

    描述:
        将检测结果写入成员4号指定目录，
        将验证报告写入成员3号指定目录。
    """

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
        if not results:
            logger.warning("No results to write")
            return output_path

        # 创建输出目录
        output_path.mkdir(parents=True, exist_ok=True)

        # 转换为 DataFrame
        df = self._results_to_dataframe(results)

        # 生成文件名
        filename = self._generate_filename(results, fmt)
        full_path = output_path / filename

        # 写入文件
        if fmt.lower() == "csv":
            df.to_csv(full_path, index=False, encoding="utf-8")
        elif fmt.lower() == "parquet":
            df.to_parquet(full_path, index=False)
        else:
            raise ValueError(f"Unsupported output format: {fmt}")

        logger.info(f"Results written to {full_path}")
        return full_path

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
        import json
        from datetime import datetime

        # 创建输出目录
        output_path.mkdir(parents=True, exist_ok=True)

        # 生成文件名
        date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"validation_report_{date_str}.json"
        full_path = output_path / filename

        # 转换datetime对象为ISO格式
        def convert_datetime(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

        # 写入JSON文件
        with open(full_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=convert_datetime)

        logger.info(f"Validation report written to {full_path}")
        return full_path

    def _results_to_dataframe(self, results: List[DetectionResult]) -> pd.DataFrame:
        """
        将 DetectionResult 列表转换为 DataFrame。

        输入:
            results (List[DetectionResult]) - 检测结果列表

        输出:
            pd.DataFrame - 转换后的 DataFrame

        功能:
            1. 提取每个 DetectionResult 的字段
            2. 将枚举类型转换为字符串值
            3. 构建并返回 DataFrame
        """
        records = []
        for result in results:
            record = {
                "market_id": result.market_id,
                "timestamp": result.timestamp,
                "is_anomaly": result.is_anomaly,
                "anomaly_type": result.anomaly_type.value if hasattr(result.anomaly_type, "value") else str(result.anomaly_type),
                "confidence": result.confidence,
                "z_score": result.z_score,
                "volume_ratio": result.volume_ratio,
                "fallback": result.fallback,
                "fallback_reason": result.fallback_reason,
                "detection_status": result.detection_status.value if hasattr(result.detection_status, "value") else str(result.detection_status),
                "review_required": result.review_required,
                "event_count": len(result.events),
            }
            # 添加事件信息（如果有，使用 Milestone 1 核心字段）
            if result.events:
                event = result.events[0]  # 取第一个事件
                record.update({
                    "event_severity": event.severity,
                    "event_yes_price": event.yes_price,
                    "event_no_price": event.no_price,
                    "event_volume_24h": event.volume_24h,
                    "event_liquidity": event.liquidity,
                    "event_description": event.description,
                    "event_source": event.source,
                })
            records.append(record)

        return pd.DataFrame(records)

    def _generate_filename(self, results: List[DetectionResult], fmt: str) -> str:
        """
        生成输出文件名。

        命名规范:
            detection_results_{date}_{market}.{format}
            例如: detection_results_20260406_POLY_001.parquet

        注意事项:
            - 若包含多个市场，market 部分设为 "multi"
            - date 格式: YYYYMMDD
        """
        if not results:
            return f"detection_results_{datetime.now().strftime('%Y%m%d')}_empty.{fmt}"

        # 获取日期
        date_str = results[0].timestamp.strftime("%Y%m%d")

        # 获取市场列表
        market_ids = {result.market_id for result in results}
        if len(market_ids) == 1:
            market_str = next(iter(market_ids))
        else:
            market_str = "multi"

        # 清理市场ID中的非法字符
        market_str = market_str.replace("/", "_").replace("\\", "_").replace(":", "_")

        return f"detection_results_{date_str}_{market_str}.{fmt.lower()}"
