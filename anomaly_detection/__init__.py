"""
Polymarket 异常检测模块（任务2）
================================
负责将成员1号提供的标准化市场数据转化为带标签的异常检测结果，
供成员4号实证分析和成员3号闭环验证使用。

对外暴露顶层 API：
    - detect_anomalies: 单次检测入口
    - run_pipeline_once: 手动执行一次检测
    - start_pipeline: 启动自动联动监控
    - create_detector_container: 创建检测器容器
"""

from anomaly_detection.api import (
    detect_anomalies,
    run_pipeline_once,
    start_pipeline,
    create_detector_container,
)

__all__ = [
    "detect_anomalies",
    "run_pipeline_once",
    "start_pipeline",
    "create_detector_container",
]
