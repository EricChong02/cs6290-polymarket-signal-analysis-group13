"""
Centralized Data Schema Module

This module defines all data field constants from Milestone 1 and threat_model_v3
to ensure consistency across the anomaly detection system.

Usage:
    from anomaly_detection.models.data_schema import CoreFields, ExtendedFields
    from anomaly_detection.models.data_schema import REQUIRED_FIELDS, validate_dataframe_columns

    # Access field names
    market_id_field = CoreFields.MARKET_ID

    # Validate DataFrame
    validate_dataframe_columns(df)
"""

from typing import List, Optional
import pandas as pd


class CoreFields:
    """
    Core data fields from Milestone 1 data model.

    These 8 fields are required for all market data records and represent
    the minimum dataset needed for anomaly detection.

    Attributes:
        MARKET_ID: Market unique identifier (str)
        TIMESTAMP: UTC timestamp (datetime)
        YES_PRICE: YES odds (0-1) (float)
        NO_PRICE: NO odds (0-1) (float)
        VOLUME_24H: 24h trading volume in USD (float)
        LIQUIDITY: Total market liquidity in USD (float)
        CATEGORY: Market category, e.g., "Politics" (str)
        ODDS_CHANGE: 5min odds change % (calculated) (float)
    """

    # Core identification and timing fields
    MARKET_ID: str = "market_id"
    TIMESTAMP: str = "timestamp"

    # Price fields
    YES_PRICE: str = "yes_price"
    NO_PRICE: str = "no_price"

    # Market metrics fields
    VOLUME_24H: str = "24h_volume"
    LIQUIDITY: str = "liquidity"
    CATEGORY: str = "category"
    ODDS_CHANGE: str = "odds_change"


class ExtendedFields:
    """
    Extended data fields from threat_model_v3.

    These fields provide additional data needed for specific threat detections
    such as spoofing, latency arbitrage, unilateral liquidity, coordinated
    liquidity, fake trade induction, and cross-market arbitrage.

    Threat Detection Mapping:
        - Spoofing Detection: CANCEL_RATE, BID_ASK_SPREAD
        - Latency Arbitrage: API_UPDATE_TIME, TRADE_COUNT
        - Unilateral Liquidity: YES_LIQUIDITY, NO_LIQUIDITY
        - Coordinated Liquidity: ACCOUNT_ID
        - Fake Trade Induction: INVESTOR_TYPE
        - Cross-Market Arbitrage: CROSS_MARKET_PRICE

    Attributes:
        CANCEL_RATE: Order cancellation rate (float)
        INVESTOR_TYPE: Type of investor (str)
        CROSS_MARKET_PRICE: Related market price for arbitrage (float)
        BID_ASK_SPREAD: Bid-ask spread (float)
        TRADE_COUNT: Number of trades (int)
        YES_LIQUIDITY: YES side liquidity (float)
        NO_LIQUIDITY: NO side liquidity (float)
        ACCOUNT_ID: Trader account identifier (str)
        API_UPDATE_TIME: API update timestamp (datetime)
    """

    # Spoofing detection fields
    CANCEL_RATE: str = "cancel_rate"
    BID_ASK_SPREAD: str = "bid_ask_spread"

    # Latency arbitrage fields
    API_UPDATE_TIME: str = "api_update_time"
    TRADE_COUNT: str = "trade_count"

    # Liquidity analysis fields
    YES_LIQUIDITY: str = "yes_liquidity"
    NO_LIQUIDITY: str = "no_liquidity"

    # Account and trader fields
    ACCOUNT_ID: str = "account_id"
    INVESTOR_TYPE: str = "investor_type"

    # Cross-market fields
    CROSS_MARKET_PRICE: str = "cross_market_price"


# List of all 8 required core field names
REQUIRED_FIELDS: List[str] = [
    CoreFields.MARKET_ID,
    CoreFields.TIMESTAMP,
    CoreFields.YES_PRICE,
    CoreFields.NO_PRICE,
    CoreFields.VOLUME_24H,
    CoreFields.LIQUIDITY,
    CoreFields.CATEGORY,
    CoreFields.ODDS_CHANGE
]

# List of all extended field names for threat model detection
THREAT_MODEL_FIELDS: List[str] = [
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


def validate_dataframe_columns(
    df: pd.DataFrame,
    required_columns: Optional[List[str]] = None
) -> None:
    """
    Validate that DataFrame contains all required columns.

    This function checks if a pandas DataFrame contains all the columns
    specified in the required_columns list. If any required columns are
    missing, it raises a ValueError with details about the missing columns.

    Args:
        df: The pandas DataFrame to validate
        required_columns: List of required column names. Defaults to REQUIRED_FIELDS

    Raises:
        ValueError: If DataFrame is empty or missing required columns
        TypeError: If df is not a pandas DataFrame

    Example:
        >>> import pandas as pd
        >>> df = pd.DataFrame({
        ...     'market_id': ['123'],
        ...     'timestamp': pd.to_datetime(['2024-01-01']),
        ...     'yes_price': [0.5],
        ...     'no_price': [0.5],
        ...     '24h_volume': [1000.0],
        ...     'liquidity': [5000.0],
        ...     'category': ['Politics'],
        ...     'odds_change': [0.05]
        ... })
        >>> validate_dataframe_columns(df)  # Passes silently

        >>> bad_df = pd.DataFrame({'market_id': ['123']})
        >>> validate_dataframe_columns(bad_df)  # Raises ValueError
        Traceback (most recent call last):
            ...
        ValueError: DataFrame missing required columns: ['timestamp', 'yes_price', ...]
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError(f"Expected pandas DataFrame, got {type(df).__name__}")

    if df.empty:
        raise ValueError("DataFrame is empty")

    if required_columns is None:
        required_columns = REQUIRED_FIELDS

    missing_columns = [col for col in required_columns if col not in df.columns]

    if missing_columns:
        raise ValueError(
            f"DataFrame missing required columns: {missing_columns}. "
            f"Required fields are: {required_columns}"
        )


def get_all_fields() -> List[str]:
    """
    Get a combined list of all core and extended field names.

    Returns:
        List of all field names from both CoreFields and ExtendedFields

    Example:
        >>> all_fields = get_all_fields()
        >>> len(all_fields)
        17
    """
    return REQUIRED_FIELDS + THREAT_MODEL_FIELDS


def get_field_description(field_name: str) -> Optional[str]:
    """
    Get human-readable description for a field name.

    Args:
        field_name: The field name to look up

    Returns:
        Description string if found, None otherwise

    Example:
        >>> get_field_description('market_id')
        'Market unique identifier (str)'
    """
    descriptions = {
        # Core fields
        CoreFields.MARKET_ID: "Market unique identifier (str)",
        CoreFields.TIMESTAMP: "UTC timestamp (datetime)",
        CoreFields.YES_PRICE: "YES odds (0-1) (float)",
        CoreFields.NO_PRICE: "NO odds (0-1) (float)",
        CoreFields.VOLUME_24H: "24h trading volume in USD (float)",
        CoreFields.LIQUIDITY: "Total market liquidity in USD (float)",
        CoreFields.CATEGORY: "Market category, e.g., 'Politics' (str)",
        CoreFields.ODDS_CHANGE: "5min odds change % (calculated) (float)",
        # Extended fields
        ExtendedFields.CANCEL_RATE: "Order cancellation rate (float)",
        ExtendedFields.INVESTOR_TYPE: "Type of investor (str)",
        ExtendedFields.CROSS_MARKET_PRICE: "Related market price for arbitrage (float)",
        ExtendedFields.BID_ASK_SPREAD: "Bid-ask spread (float)",
        ExtendedFields.TRADE_COUNT: "Number of trades (int)",
        ExtendedFields.YES_LIQUIDITY: "YES side liquidity (float)",
        ExtendedFields.NO_LIQUIDITY: "NO side liquidity (float)",
        ExtendedFields.ACCOUNT_ID: "Trader account identifier (str)",
        ExtendedFields.API_UPDATE_TIME: "API update timestamp (datetime)",
    }
    return descriptions.get(field_name)
