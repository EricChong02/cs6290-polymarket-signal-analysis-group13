"""
Tests for enum definitions module.

Validates AnomalyType enum has all required threat types from threat_model_v3.
"""

import pytest
from anomaly_detection.models.enums import AnomalyType


def test_nine_threat_types_exist():
    """
    Test that AnomalyType enum has all 9 threat types from threat_model_v3.

    Threat Types:
    1. WASH_TRADING - 洗盘交易 (keep existing)
    2. SPOOFING - 虚假挂单
    3. VOLUME_PRICE_DIVERGENCE - 量价背离
    4. UNILATERAL_LIQUIDITY - 单边流动性操纵
    5. LATENCY_ARBITRAGE - 时间差套利
    6. ODDS_MANIPULATION - 短期赔率爆炒
    7. COORDINATED_LIQUIDITY - 协同流动性注入/抽离
    8. CROSS_MARKET_ARBITRAGE - 跨市场套利操纵
    9. FAKE_TRADE_INDUCTION - 虚假成交诱导
    Plus: NORMAL and UNKNOWN
    """
    # All 9 threat types + NORMAL + UNKNOWN = 11 total
    # Note: NONE is an alias for NORMAL, not a separate member
    expected_count = 11

    # Check all 9 threat types exist
    threat_types = [
        AnomalyType.WASH_TRADING,
        AnomalyType.SPOOFING,
        AnomalyType.VOLUME_PRICE_DIVERGENCE,
        AnomalyType.UNILATERAL_LIQUIDITY,
        AnomalyType.LATENCY_ARBITRAGE,
        AnomalyType.ODDS_MANIPULATION,
        AnomalyType.COORDINATED_LIQUIDITY,
        AnomalyType.CROSS_MARKET_ARBITRAGE,
        AnomalyType.FAKE_TRADE_INDUCTION,
    ]

    # Check NORMAL and UNKNOWN exist
    assert AnomalyType.NORMAL is not None
    assert AnomalyType.UNKNOWN is not None

    # Check total count
    assert len(AnomalyType) == expected_count, \
        f"Expected {expected_count} enum members, got {len(AnomalyType)}"


def test_threat_type_values_are_strings():
    """Test that all threat type enum values are lowercase strings."""
    threat_types = [
        AnomalyType.WASH_TRADING,
        AnomalyType.SPOOFING,
        AnomalyType.VOLUME_PRICE_DIVERGENCE,
        AnomalyType.UNILATERAL_LIQUIDITY,
        AnomalyType.LATENCY_ARBITRAGE,
        AnomalyType.ODDS_MANIPULATION,
        AnomalyType.COORDINATED_LIQUIDITY,
        AnomalyType.CROSS_MARKET_ARBITRAGE,
        AnomalyType.FAKE_TRADE_INDUCTION,
    ]

    for threat in threat_types:
        assert isinstance(threat.value, str)
        assert threat.value == threat.value.lower()


def test_backward_compatibility_aliases():
    """Test that old names still work for backward compatibility."""
    # These should still be accessible
    assert hasattr(AnomalyType, 'INFORMED_TRADING')
    assert hasattr(AnomalyType, 'FAKE_ORDER')
    assert hasattr(AnomalyType, 'LOW_LIQ_MANIPULATION')
    assert hasattr(AnomalyType, 'PRICE_JUMP_ONLY')


def test_wash_trading_retained():
    """Test that WASH_TRADING is retained from original enum."""
    assert AnomalyType.WASH_TRADING.value == "wash_trading"


def test_normal_and_unknown_exist():
    """Test that NORMAL and UNKNOWN types exist."""
    assert AnomalyType.NORMAL.value == "normal"
    assert AnomalyType.UNKNOWN.value == "unknown"
