"""
Unit tests for data schema module.

Tests centralized data schema constants and validation functions.
"""

import pytest
import pandas as pd
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from anomaly_detection.models.data_schema import CoreFields, ExtendedFields, REQUIRED_FIELDS, THREAT_MODEL_FIELDS, validate_dataframe_columns


class TestCoreFields:
    """Test CoreFields class has all required Milestone 1 fields."""

    def test_market_id_exists(self):
        assert hasattr(CoreFields, 'MARKET_ID')
        assert CoreFields.MARKET_ID == "market_id"

    def test_timestamp_exists(self):
        assert hasattr(CoreFields, 'TIMESTAMP')
        assert CoreFields.TIMESTAMP == "timestamp"

    def test_yes_price_exists(self):
        assert hasattr(CoreFields, 'YES_PRICE')
        assert CoreFields.YES_PRICE == "yes_price"

    def test_no_price_exists(self):
        assert hasattr(CoreFields, 'NO_PRICE')
        assert CoreFields.NO_PRICE == "no_price"

    def test_volume_24h_exists(self):
        assert hasattr(CoreFields, 'VOLUME_24H')
        assert CoreFields.VOLUME_24H == "24h_volume"

    def test_liquidity_exists(self):
        assert hasattr(CoreFields, 'LIQUIDITY')
        assert CoreFields.LIQUIDITY == "liquidity"

    def test_category_exists(self):
        assert hasattr(CoreFields, 'CATEGORY')
        assert CoreFields.CATEGORY == "category"

    def test_odds_change_exists(self):
        assert hasattr(CoreFields, 'ODDS_CHANGE')
        assert CoreFields.ODDS_CHANGE == "odds_change"


class TestExtendedFields:
    """Test ExtendedFields class has all threat_model_v3 extended fields."""

    def test_cancel_rate_exists(self):
        assert hasattr(ExtendedFields, 'CANCEL_RATE')
        assert ExtendedFields.CANCEL_RATE == "cancel_rate"

    def test_investor_type_exists(self):
        assert hasattr(ExtendedFields, 'INVESTOR_TYPE')
        assert ExtendedFields.INVESTOR_TYPE == "investor_type"

    def test_cross_market_price_exists(self):
        assert hasattr(ExtendedFields, 'CROSS_MARKET_PRICE')
        assert ExtendedFields.CROSS_MARKET_PRICE == "cross_market_price"

    def test_bid_ask_spread_exists(self):
        assert hasattr(ExtendedFields, 'BID_ASK_SPREAD')
        assert ExtendedFields.BID_ASK_SPREAD == "bid_ask_spread"

    def test_trade_count_exists(self):
        assert hasattr(ExtendedFields, 'TRADE_COUNT')
        assert ExtendedFields.TRADE_COUNT == "trade_count"

    def test_yes_liquidity_exists(self):
        assert hasattr(ExtendedFields, 'YES_LIQUIDITY')
        assert ExtendedFields.YES_LIQUIDITY == "yes_liquidity"

    def test_no_liquidity_exists(self):
        assert hasattr(ExtendedFields, 'NO_LIQUIDITY')
        assert ExtendedFields.NO_LIQUIDITY == "no_liquidity"

    def test_account_id_exists(self):
        assert hasattr(ExtendedFields, 'ACCOUNT_ID')
        assert ExtendedFields.ACCOUNT_ID == "account_id"

    def test_api_update_time_exists(self):
        assert hasattr(ExtendedFields, 'API_UPDATE_TIME')
        assert ExtendedFields.API_UPDATE_TIME == "api_update_time"


class TestRequiredFields:
    """Test REQUIRED_FIELDS list configuration."""

    def test_has_exactly_8_fields(self):
        """REQUIRED_FIELDS must have exactly 8 core fields."""
        assert len(REQUIRED_FIELDS) == 8

    def test_contains_all_core_fields(self):
        """REQUIRED_FIELDS must contain all 8 core field constants."""
        expected_fields = [
            CoreFields.MARKET_ID,
            CoreFields.TIMESTAMP,
            CoreFields.YES_PRICE,
            CoreFields.NO_PRICE,
            CoreFields.VOLUME_24H,
            CoreFields.LIQUIDITY,
            CoreFields.CATEGORY,
            CoreFields.ODDS_CHANGE
        ]
        for field in expected_fields:
            assert field in REQUIRED_FIELDS, f"Missing field: {field}"


class TestThreatModelFields:
    """Test THREAT_MODEL_FIELDS list configuration."""

    def test_contains_extended_fields(self):
        """THREAT_MODEL_FIELDS must contain all extended field constants."""
        expected_fields = [
            ExtendedFields.CANCEL_RATE,
            ExtendedFields.INVESTOR_TYPE,
            ExtendedFields.CROSS_MARKET_PRICE,
            ExtendedFields.BID_ASK_SPREAD,
            ExtendedFields.TRADE_COUNT,
            ExtendedFields.YES_LIQUIDITY,
            ExtendedFields.NO_LIQUIDITY,
            ExtendedFields.ACCOUNT_ID,
            ExtendedFields.API_UPDATE_TIME
        ]
        for field in expected_fields:
            assert field in THREAT_MODEL_FIELDS, f"Missing field: {field}"


class TestValidateDataFrameColumns:
    """Test validate_dataframe_columns function."""

    def test_valid_dataframe_passes(self):
        """DataFrame with all required fields should pass validation."""
        df = pd.DataFrame({
            'market_id': ['123'],
            'timestamp': pd.to_datetime(['2024-01-01']),
            'yes_price': [0.5],
            'no_price': [0.5],
            '24h_volume': [1000.0],
            'liquidity': [5000.0],
            'category': ['Politics'],
            'odds_change': [0.05]
        })
        # Should not raise
        validate_dataframe_columns(df)

    def test_missing_required_field_raises(self):
        """DataFrame missing a required field should raise ValueError."""
        df = pd.DataFrame({
            'market_id': ['123'],
            'timestamp': pd.to_datetime(['2024-01-01']),
            # missing yes_price
            'no_price': [0.5],
            '24h_volume': [1000.0],
            'liquidity': [5000.0],
            'category': ['Politics'],
            'odds_change': [0.05]
        })
        with pytest.raises(ValueError) as exc_info:
            validate_dataframe_columns(df)
        assert "yes_price" in str(exc_info.value)

    def test_empty_dataframe_raises(self):
        """Empty DataFrame should raise ValueError."""
        df = pd.DataFrame()
        with pytest.raises(ValueError) as exc_info:
            validate_dataframe_columns(df)
        assert "empty" in str(exc_info.value).lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
