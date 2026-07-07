"""Pydantic data models for the BTC testing system."""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PricePoint(BaseModel):
    """Single price data point with timestamp."""
    timestamp: str
    price: float


class OHLCVPoint(BaseModel):
    """OHLCV data point."""
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class BtcPriceResponse(BaseModel):
    """Current BTC price response."""
    price: float
    change_24h: float
    change_percent_24h: float
    high_24h: float
    low_24h: float
    update_time: str


class IndicatorData(BaseModel):
    """Technical indicator values."""
    timestamp: str
    price: float
    sma_7: Optional[float] = None
    sma_25: Optional[float] = None
    sma_99: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    rsi_14: Optional[float] = None
    upper_band: Optional[float] = None
    middle_band: Optional[float] = None
    lower_band: Optional[float] = None
    support: Optional[float] = None
    resistance: Optional[float] = None


class PredictionPoint(BaseModel):
    """A single prediction data point."""
    timestamp: str
    predicted_price: float
    upper_bound: float  # Confidence interval upper
    lower_bound: float  # Confidence interval lower
    confidence: float  # 0-1 confidence score
    stop_loss_risk: bool = False  # True if predicted drop exceeds 5% from current price


class PredictionResponse(BaseModel):
    """Full prediction response."""
    current_price: float
    predicted_trend: str  # "bullish", "bearish", "neutral"
    prediction_days: int
    predictions: List[PredictionPoint]
    support_level: float
    resistance_level: float
    next_support: float
    next_resistance: float
    volatility: float
    risk_level: str  # "low", "medium", "high", "extreme"
    update_time: str


class TradeRecord(BaseModel):
    """Single trade record from backtest."""
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    action: str  # "buy" or "sell"
    pnl: float
    pnl_percent: float
    reason: str


class BacktestResponse(BaseModel):
    """Complete backtest result."""
    initial_capital: float
    final_capital: float
    total_return: float
    total_return_percent: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    max_drawdown: float
    max_drawdown_percent: float
    sharpe_ratio: float
    buy_hold_return_percent: float
    strategy_beat_buy_hold: bool
    trades: List[TradeRecord]
    equity_curve: List[PricePoint]
    backtest_days: int
    update_time: str


class AlertLevel(BaseModel):
    """Alert threshold and current status."""
    type: str  # "price", "rsi", "volatility"
    level: str  # "info", "warning", "danger", "critical"
    message: str
    current_value: float
    threshold_value: float
    timestamp: str


class AlertResponse(BaseModel):
    """Current alerts and warnings."""
    alerts: List[AlertLevel]
    total_alerts: int
    danger_count: int
    warning_count: int
    info_count: int


class TimeframePrediction(BaseModel):
    """Predictions for a single timeframe (1h, 4h, 1d)."""
    timeframe: str  # '1h', '4h', '1d'
    label: str  # '1小时', '4小时', '1天'
    current_price: float
    predicted_trend: str  # "bullish", "bearish", "neutral"
    prediction_periods: int
    predictions: List[PredictionPoint]
    support_level: float
    resistance_level: float
    volatility: float
    risk_level: str  # "low", "medium", "high", "extreme"


class MultiTimeframePredictionResponse(BaseModel):
    """Prediction response with multiple timeframes."""
    timeframes: List[TimeframePrediction]
    update_time: str


class PredictionBacktestResponse(BaseModel):
    """Backtest result based on predicted prices."""
    timeframe: str
    initial_capital: float
    final_capital: float
    total_return_percent: float
    total_trades: int
    win_rate: float
    max_drawdown_percent: float
    sharpe_ratio: float
    trades: List[TradeRecord]
    equity_curve: List[PricePoint]
    update_time: str


class HistoryResponse(BaseModel):
    """Historical data response."""
    ohlcv: List[OHLCVPoint]
    indicators: List[IndicatorData]
    total_points: int
