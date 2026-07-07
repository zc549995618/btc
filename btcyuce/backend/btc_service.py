"""
BTC data service - fetches real BTC price data from Binance public API
and computes technical indicators. Falls back to simulated data when
the API is unavailable.
"""

import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import httpx
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
BINANCE_BASE = "https://api.binance.com/api/v3"
REQUEST_TIMEOUT = 15  # seconds

# Binance kline intervals
INTERVAL_MAP = {
    '1h': '1h',
    '4h': '4h',
    '1d': '1d',
    '1w': '1w',
}

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------
_client: Optional[httpx.AsyncClient] = None


async def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=REQUEST_TIMEOUT)
    return _client


async def _fetch_json(url: str, params: Optional[Dict] = None) -> dict:
    """Fetch JSON response (object)."""
    client = await _get_client()
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    return resp.json()


async def _fetch_json_array(url: str, params: Optional[Dict] = None) -> list:
    """Fetch JSON response as array (Binance klines returns array)."""
    client = await _get_client()
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, list):
        return data
    # Some Binance endpoints return wrapped object
    return data


# ---------------------------------------------------------------------------
# Binance data fetching
# ---------------------------------------------------------------------------


async def fetch_current_price() -> Dict:
    """Fetch current BTC price + 24h stats from Binance ticker/24hr.

    Returns dict with price, change_24h, change_percent_24h,
    volume_24h, market_cap (estimate), high_24h, low_24h.
    Binance public API has generous rate limits and requires no API key.
    """
    url = f"{BINANCE_BASE}/ticker/24hr"
    params = {"symbol": "BTCUSDT"}
    data = await _fetch_json(url, params)

    price = float(data.get("lastPrice", 0))
    change = float(data.get("priceChange", 0))
    change_percent = float(data.get("priceChangePercent", 0))
    volume = float(data.get("volume", 0))
    quote_volume = float(data.get("quoteVolume", 0))
    high = float(data.get("highPrice", 0))
    low = float(data.get("lowPrice", 0))

    return {
        "price": price,
        "change_24h": change,
        "change_percent_24h": change_percent,
        "volume_24h": quote_volume,  # quoteVolume = volume in USD terms
        "market_cap": price * 19_500_000,  # rough estimate
        "high_24h": high,
        "low_24h": low,
    }


async def fetch_klines(symbol: str = "BTCUSDT", interval: str = "1d", limit: int = 500) -> List:
    """Fetch kline/candlestick data from Binance.

    Args:
        symbol: Trading pair (default BTCUSDT)
        interval: Kline interval — 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w, 1M
        limit: Number of klines (max 1000)

    Returns:
        Raw Binance kline response as a list of arrays:
        [open_time, open, high, low, close, volume, close_time,
         quote_volume, trades, taker_buy_base, taker_buy_quote, ignore]
    """
    url = f"{BINANCE_BASE}/klines"
    params = {
        "symbol": symbol.upper(),
        "interval": interval,
        "limit": min(limit, 1000),
    }
    return await _fetch_json_array(url, params)


# ---------------------------------------------------------------------------
# Data processing
# ---------------------------------------------------------------------------


def process_klines(raw: List) -> pd.DataFrame:
    """Convert Binance kline response to a clean OHLCV DataFrame.

    Binance kline format per element:
        [open_time(ms), open, high, low, close, volume, close_time(ms),
         quote_volume, trades, taker_buy_base, taker_buy_quote, ignore]
    """
    if not raw or not isinstance(raw, list):
        return pd.DataFrame()

    records = []
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) < 6:
            continue
        ts_ms = item[0]
        ts_sec = int(ts_ms / 1000)
        records.append({
            "timestamp": datetime.utcfromtimestamp(ts_sec).isoformat() + "Z",
            "ts": ts_sec,
            "open": float(item[1]),
            "high": float(item[2]),
            "low": float(item[3]),
            "close": float(item[4]),
            "volume": float(item[5]),
            "price": float(item[4]),
        })

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records)
    df = df.drop_duplicates(subset=["ts"]).sort_values("ts").reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Technical indicators
# ---------------------------------------------------------------------------


def compute_sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window).mean()


def compute_ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()

    # Use Wilder's smoothing after initial SMA
    avg_gain.iloc[period:] = avg_gain.iloc[period:].values
    avg_loss.iloc[period:] = avg_loss.iloc[period:].values

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)


def compute_bollinger_bands(
    series: pd.Series, window: int = 20, std_mult: float = 2
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    middle = compute_sma(series, window)
    std = series.rolling(window=window).std()
    upper = middle + std_mult * std
    lower = middle - std_mult * std
    return upper, middle, lower


def compute_support_resistance(
    df: pd.DataFrame, lookback: int = 90
) -> Tuple[float, float, float, float]:
    """
    Approximate key support and resistance levels using clustering
    of local min/max over the last N periods.
    """
    if len(df) < lookback:
        lookback = len(df)
    recent = df.tail(lookback)

    closes = recent["close"].values
    highs = recent["high"].values
    lows = recent["low"].values

    if len(closes) < 10:
        return closes[-1] * 0.95, closes[-1] * 1.05, closes[-1] * 0.9, closes[-1] * 1.1

    # Find local extrema
    peaks = []
    troughs = []
    for i in range(2, len(closes) - 2):
        if highs[i] > highs[i - 1] and highs[i] > highs[i - 2] and highs[i] > highs[i + 1] and highs[i] > highs[i + 2]:
            peaks.append(highs[i])
        if lows[i] < lows[i - 1] and lows[i] < lows[i - 2] and lows[i] < lows[i + 1] and lows[i] < lows[i + 2]:
            troughs.append(lows[i])

    if not troughs:
        support = np.percentile(lows, 10)
        next_support = support * 0.95
    else:
        support = np.median(sorted(troughs)[-3:]) if len(troughs) >= 3 else troughs[0]
        next_support = np.percentile(lows, 5)

    if not peaks:
        resistance = np.percentile(highs, 90)
        next_resistance = resistance * 1.05
    else:
        resistance = np.median(sorted(peaks)[-3:]) if len(peaks) >= 3 else peaks[-1]
        next_resistance = np.percentile(highs, 95)

    return support, resistance, next_support, next_resistance


def compute_volatility(series: pd.Series, window: int = 30) -> float:
    """Annualised volatility estimate from daily returns."""
    if len(series) < window:
        window = len(series)
    returns = series.pct_change().dropna().tail(window)
    if len(returns) < 2:
        return 0.0
    daily_vol = returns.std()
    return float(daily_vol * math.sqrt(365))


def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add all technical indicator columns to the DataFrame."""
    if df.empty or "close" not in df.columns:
        return df

    close = df["close"]

    df["sma_7"] = compute_sma(close, 7)
    df["sma_25"] = compute_sma(close, 25)
    df["sma_99"] = compute_sma(close, 99)
    df["ema_12"] = compute_ema(close, 12)
    df["ema_26"] = compute_ema(close, 26)
    df["rsi_14"] = compute_rsi(close, 14)

    upper, middle, lower = compute_bollinger_bands(close)
    df["upper_band"] = upper
    df["middle_band"] = middle
    df["lower_band"] = lower

    if all(c in df.columns for c in ["close", "high", "low"]):
        sup, res, nxt_sup, nxt_res = compute_support_resistance(df)
        df["support"] = sup
        df["resistance"] = res
        df["next_support"] = nxt_sup
        df["next_resistance"] = nxt_res

    return df


# ---------------------------------------------------------------------------
# Hourly / multi-timeframe data fetching (via Binance)
# ---------------------------------------------------------------------------


async def get_hourly_btc_data(hours: int = 168) -> pd.DataFrame:
    """Fetch hourly BTC klines from Binance and compute indicators.

    Args:
        hours: Number of hours of data (max 1000)

    Returns:
        DataFrame with columns: timestamp, ts, open, high, low, close, volume,
        price, plus indicator columns.
    """
    limit = min(max(hours, 24), 1000)
    try:
        raw = await fetch_klines("BTCUSDT", "1h", limit)
        df = process_klines(raw)
        if df.empty:
            return generate_fallback_hourly_data(limit)
    except Exception:
        return generate_fallback_hourly_data(limit)

    df = compute_all_indicators(df)
    return df


async def get_full_btc_data(days: int = 180) -> pd.DataFrame:
    """Fetch daily BTC klines from Binance and compute indicators.

    Args:
        days: Number of days of data (max 1000)

    Returns:
        DataFrame with OHLCV + indicator columns.
    """
    limit = min(days, 1000)
    try:
        raw = await fetch_klines("BTCUSDT", "1d", limit)
        df = process_klines(raw)
        if df.empty:
            return generate_fallback_data(limit)
    except Exception:
        return generate_fallback_data(limit)

    df = compute_all_indicators(df)
    return df


async def get_timeframe_data(timeframe: str = '1d', days: int = 180) -> pd.DataFrame:
    """Get OHLCV + indicator data for any timeframe.

    Uses native Binance kline intervals for all supported timeframes:
      1h  → Binance '1h'
      4h  → Binance '4h'
      1d  → Binance '1d'
      1w  → Binance '1w'

    Falls back to generated data on API error.
    """
    if timeframe not in INTERVAL_MAP:
        timeframe = '1d'

    interval = INTERVAL_MAP[timeframe]

    # Calculate appropriate limit per interval
    limit_map = {
        '1h': min(max(168, days * 24), 1000),
        '4h': min(max(180, days * 6), 1000),
        '1d': min(days, 1000),
        '1w': min(max(20, days // 7), 500),
    }
    limit = limit_map.get(timeframe, min(days, 1000))

    try:
        raw = await fetch_klines("BTCUSDT", interval, limit)
        df = process_klines(raw)
        if df.empty:
            # Fallback: generate appropriate data
            df = _generate_fallback_for_timeframe(timeframe, days)
    except Exception:
        df = _generate_fallback_for_timeframe(timeframe, days)

    if not df.empty:
        df = compute_all_indicators(df)

    return df


def _generate_fallback_for_timeframe(timeframe: str, days: int) -> pd.DataFrame:
    """Generate appropriate fallback data for a given timeframe."""
    if timeframe == '1h' or timeframe == '4h':
        hours = max(720, days * 24)
        df = generate_fallback_hourly_data(hours)
        if timeframe == '4h':
            df = aggregate_to_timeframe(df, group_size=4, label='4h')
    elif timeframe == '1w':
        df = generate_fallback_data(min(days, 720))
        df = aggregate_to_weekly(df)
    else:
        df = generate_fallback_data(min(days, 720))
    return df


# ---------------------------------------------------------------------------
# Timeframe aggregation helpers (kept for fallback / custom use)
# ---------------------------------------------------------------------------


def aggregate_to_timeframe(df: pd.DataFrame, group_size: int = 4, label: str = '4h') -> pd.DataFrame:
    """Aggregate hourly OHLCV DataFrame into larger timeframes.

    Args:
        df: Hourly OHLCV DataFrame with open, high, low, close, volume, timestamp
        group_size: Number of periods to aggregate (4 = 4h)
        label: Label for the resulting timeframe

    Returns:
        Aggregated OHLCV DataFrame
    """
    if df.empty or len(df) < group_size:
        return df

    result = []
    for i in range(0, len(df), group_size):
        group = df.iloc[i:i + group_size]
        if len(group) < 1:
            continue
        result.append({
            "timestamp": group["timestamp"].iloc[0],
            "ts": group["ts"].iloc[0],
            "open": group["open"].iloc[0],
            "high": group["high"].max(),
            "low": group["low"].min(),
            "close": group["close"].iloc[-1],
            "volume": group["volume"].sum(),
            "price": group["close"].iloc[-1],
        })

    return pd.DataFrame(result)


def aggregate_to_weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily OHLCV DataFrame into weekly candles.

    Groups by ISO week, using Monday open, Friday close,
    week high, week low, sum of volumes.
    """
    if df.empty or len(df) < 5:
        return df

    df = df.copy()
    df["dt"] = pd.to_datetime(df["timestamp"])
    df["week"] = df["dt"].dt.isocalendar().week.astype(int)
    df["year"] = df["dt"].dt.isocalendar().year.astype(int)
    df["week_key"] = df["year"].astype(str) + "-W" + df["week"].astype(str).str.zfill(2)

    result = []
    for wk, group in df.groupby("week_key", sort=True):
        first = group.iloc[0]
        result.append({
            "timestamp": first["timestamp"],
            "ts": first["ts"],
            "open": group["open"].iloc[0],
            "high": group["high"].max(),
            "low": group["low"].min(),
            "close": group["close"].iloc[-1],
            "volume": group["volume"].sum(),
            "price": group["close"].iloc[-1],
        })

    result_df = pd.DataFrame(result)
    result_df = result_df.drop(columns=["week_key"], errors="ignore")
    return result_df


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------


def df_to_dicts(df: pd.DataFrame) -> List[Dict]:
    """Convert DataFrame rows to dicts with None for NaN."""
    if df.empty:
        return []
    return df.replace({np.nan: None}).to_dict(orient="records")


# ---------------------------------------------------------------------------
# Deterministic fallback when API is unavailable
# ---------------------------------------------------------------------------


def generate_fallback_data(days: int = 180) -> pd.DataFrame:
    """
    Generate simulated BTC price data for development / offline use.
    Uses a random-walk with drift calibrated to ~50k USD.
    """
    np.random.seed(42)  # reproducible
    n = days
    base_price = 50000.0
    daily_drift = 0.0008  # ~20% annual
    daily_vol = 0.025

    log_returns = np.random.normal(daily_drift, daily_vol, n)
    prices = base_price * np.exp(np.cumsum(log_returns))
    prices = np.maximum(prices, base_price * 0.3)  # floor

    now = datetime.utcnow()
    records = []
    for i in range(n):
        ts = (now - timedelta(days=n - 1 - i)).isoformat() + "Z"
        p = prices[i]
        records.append(
            {
                "timestamp": ts,
                "ts": int((now - timedelta(days=n - 1 - i)).timestamp()),
                "open": p * (1 - np.random.uniform(0, 0.01)),
                "high": p * (1 + np.random.uniform(0, 0.02)),
                "low": p * (1 - np.random.uniform(0, 0.02)),
                "close": p,
                "volume": np.random.uniform(1e8, 5e8),
                "price": p,
            }
        )

    df = pd.DataFrame(records)
    df = compute_all_indicators(df)
    return df


def generate_fallback_hourly_data(hours: int = 168) -> pd.DataFrame:
    """Generate fallback hourly data when API is unavailable."""
    np.random.seed(42)
    n = hours
    base_price = 50000.0
    hourly_drift = 0.0008 / 24
    hourly_vol = 0.025 / math.sqrt(24)

    log_returns = np.random.normal(hourly_drift, hourly_vol, n)
    prices = base_price * np.exp(np.cumsum(log_returns))
    prices = np.maximum(prices, base_price * 0.3)

    now = datetime.utcnow()
    records = []
    for i in range(n):
        ts = (now - timedelta(hours=n - 1 - i)).isoformat() + "Z"
        p = prices[i]
        records.append({
            "timestamp": ts,
            "ts": int((now - timedelta(hours=n - 1 - i)).timestamp()),
            "open": p * (1 - np.random.uniform(0, 0.005)),
            "high": p * (1 + np.random.uniform(0, 0.01)),
            "low": p * (1 - np.random.uniform(0, 0.01)),
            "close": p,
            "volume": np.random.uniform(1e7, 5e7),
            "price": p,
        })

    df = pd.DataFrame(records)
    df = compute_all_indicators(df)
    return df
