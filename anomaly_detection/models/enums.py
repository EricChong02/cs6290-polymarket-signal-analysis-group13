"""
枚举定义模块
============
定义异常检测模块中使用的所有枚举类型。
"""

from enum import Enum


class AnomalyType(Enum):
    """
    异常类型标签枚举。
    用于标注检测到的异常属于哪种市场操纵模式。

    Based on threat_model_v3.md with 9 threat types + NORMAL + UNKNOWN.

    威胁类型 (Threat Types):
        WASH_TRADING            - 洗盘交易（量增价稳：成交量激增但赔率几乎不变）
        SPOOFING                - 虚假挂单（大量虚假挂单制造虚假流动性后快速撤单）
        VOLUME_PRICE_DIVERGENCE - 量价背离（成交量与价格走势出现背离）
        UNILATERAL_LIQUIDITY    - 单边流动性操纵（单边流动性注入或抽离操纵市场）
        LATENCY_ARBITRAGE       - 时间差套利（利用系统延迟进行套利）
        ODDS_MANIPULATION       - 短期赔率爆炒（短期内快速操纵赔率）
        COORDINATED_LIQUIDITY   - 协同流动性注入/抽离（多个账户协同操纵流动性）
        CROSS_MARKET_ARBITRAGE  - 跨市场套利操纵（利用跨市场价差进行操纵）
        FAKE_TRADE_INDUCTION    - 虚假成交诱导（通过虚假成交诱导其他交易者）

    状态类型 (Status Types):
        NORMAL                  - 正常（未检测到异常）
        UNKNOWN                 - 无法分类（检测到异常但不符合任何已知操纵模式）

    向后兼容别名 (Backward Compatibility Aliases):
        INFORMED_TRADING        -> VOLUME_PRICE_DIVERGENCE (知情交易映射到量价背离)
        FAKE_ORDER              -> SPOOFING (虚假挂单映射到虚假挂单)
        LOW_LIQ_MANIPULATION    -> UNILATERAL_LIQUIDITY (低流动性操纵映射到单边流动性)
        PRICE_JUMP_ONLY         -> ODDS_MANIPULATION (纯价格跳变映射到短期赔率爆炒)
    """
    # 9 Core Threat Types from threat_model_v3
    WASH_TRADING = "wash_trading"
    SPOOFING = "spoofing"
    VOLUME_PRICE_DIVERGENCE = "volume_price_divergence"
    UNILATERAL_LIQUIDITY = "unilateral_liquidity"
    LATENCY_ARBITRAGE = "latency_arbitrage"
    ODDS_MANIPULATION = "odds_manipulation"
    COORDINATED_LIQUIDITY = "coordinated_liquidity"
    CROSS_MARKET_ARBITRAGE = "cross_market_arbitrage"
    FAKE_TRADE_INDUCTION = "fake_trade_induction"

    # Status Types
    NORMAL = "normal"
    UNKNOWN = "unknown"

    # Backward Compatibility Aliases (mapped to new threat types)
    INFORMED_TRADING = "volume_price_divergence"  # 知情交易 -> 量价背离
    FAKE_ORDER = "spoofing"  # 虚假挂单 -> 虚假挂单
    LOW_LIQ_MANIPULATION = "unilateral_liquidity"  # 低流动性操纵 -> 单边流动性
    PRICE_JUMP_ONLY = "odds_manipulation"  # 纯价格跳变 -> 短期赔率爆炒
    NONE = "normal"  # NONE -> NORMAL (for backward compatibility)


class DetectionStatus(Enum):
    """
    检测状态枚举。
    表示单次检测执行的状态，用于区分正常完成、数据不足降级、错误等情况。

    枚举值:
        OK                - 检测正常完成，结果可信
        INSUFFICIENT_DATA - 数据不足（如数据点数 < window_size），触发降级逻辑
        ERROR             - 所有检测器均失败，无法给出判定
        FALLBACK          - 主检测器失败，已降级至兜底检测器，结果仍可用但需注意
    """
    OK = "ok"
    INSUFFICIENT_DATA = "insufficient_data"
    ERROR = "error"
    FALLBACK = "fallback"
