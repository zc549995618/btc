"""
BTC 测试系统 — FastAPI 后端
提供 BTC 实时价格、技术指标、价格预测、回测和预警。
数据来源：Binance 公开 API（无需 API Key），CoinGecko 备选已废弃。
"""

import asyncio
import logging
import traceback
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import numpy as np

from models import (
    AlertResponse,
    BacktestResponse,
    BtcPriceResponse,
    HistoryResponse,
    IndicatorData,
    MultiTimeframePredictionResponse,
    OHLCVPoint,
    PredictionBacktestResponse,
    PredictionResponse,
    PredictionPoint,
    PricePoint,
    TimeframePrediction,
    TradeRecord,
    AlertLevel,
)
from btc_service import (
    compute_all_indicators,
    compute_volatility,
    fetch_current_price,
    get_full_btc_data,
    get_hourly_btc_data,
    get_timeframe_data,
    aggregate_to_timeframe,
    aggregate_to_weekly,
    df_to_dicts,
    generate_fallback_data,
    generate_fallback_hourly_data,
)
from prediction_model import (
    get_alert_levels,
    compute_risk_level,
    predict_future_prices,
    predict_future_prices_timeframe,
    run_backtest,
    run_trend_backtest,
    run_backtest_on_predictions,
    detect_market_phase,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
)
logger = logging.getLogger("btc-api")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="BTC Testing System",
    description="Bitcoin backtesting, prediction, and alert system",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Data cache
# ---------------------------------------------------------------------------
_data_cache = {"df": None, "timestamp": None, "days": 0, "fallback": False}


async def _load_data(days: int = 180) -> "pd.DataFrame":
    """Load data from cache or fetch fresh."""
    from btc_service import get_full_btc_data

    now = datetime.utcnow()
    cache = _data_cache

    if cache["df"] is not None and cache["days"] == days:
        age = (now - cache["timestamp"]).total_seconds()
        if age < 60:  # cache for 60s
            return cache["df"]

    try:
        df = await get_full_btc_data(days)
        if df.empty:
            raise ValueError("Empty DataFrame from API")
        cache["fallback"] = False
        logger.info(f"Fetched {len(df)} data points from Binance")
    except Exception as exc:
        logger.warning(f"Binance API error: {exc}. Using fallback data.")
        df = generate_fallback_data(days)
        cache["fallback"] = True
        logger.info(f"Generated {len(df)} fallback data points")

    cache["df"] = df
    cache["timestamp"] = now
    cache["days"] = days
    return df


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _get_df_or_raise(days: int = 180):
    """Synchronous helper for endpoints that got called without awaiting _load_data first.

    This is a hack for sync endpoint wrappers. Prefer async endpoints.
    """
    import asyncio

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_load_data(days))
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/btc/price", response_model=BtcPriceResponse)
async def get_btc_price():
    """Current BTC price with 24h change."""
    try:
        price_data = await fetch_current_price()
    except Exception as exc:
        logger.warning(f"Failed to fetch current price: {exc}")
        # Use last close from history
        df = await _load_data(30)
        if not df.empty:
            price_data = {
                "price": df["close"].iloc[-1],
                "change_24h": df["close"].iloc[-1] - df["close"].iloc[-2] if len(df) > 1 else 0,
                "change_percent_24h": (
                    (df["close"].iloc[-1] / df["close"].iloc[-2] - 1) * 100 if len(df) > 1 and df["close"].iloc[-2] > 0 else 0
                ),
            }
            price_data["volume_24h"] = df["volume"].iloc[-1] if "volume" in df.columns else 0
            price_data["market_cap"] = price_data["price"] * 19_500_000  # rough estimate
        else:
            price_data = {
                "price": 50000,
                "change_24h": 0,
                "change_percent_24h": 0,
                "volume_24h": 0,
                "market_cap": 0,
            }

    return BtcPriceResponse(
        price=float(price_data.get("price", 0)),
        change_24h=float(price_data.get("change_24h", 0)),
        change_percent_24h=float(price_data.get("change_percent_24h", 0)),
        high_24h=float(price_data.get("high_24h", price_data.get("price", 0) * 1.02)),
        low_24h=float(price_data.get("low_24h", price_data.get("price", 0) * 0.98)),
        update_time=datetime.utcnow().isoformat() + "Z",
    )


@app.get("/api/btc/history", response_model=HistoryResponse)
async def get_btc_history(days: int = 180, timeframe: str = '1d'):
    """Historical OHLCV and indicator data for various timeframes.

    Args:
        days: Number of days of history (only used for '1d' and '1w' timeframes)
        timeframe: One of '1h' (hourly), '4h' (4-hour), '1d' (daily), '1w' (weekly)
    """
    # Compute appropriate data for the requested timeframe
    df = await get_timeframe_data(timeframe, days)

    if df.empty:
        raise HTTPException(status_code=503, detail="No data available")

    ohlcv_records = []
    for _, row in df.iterrows():
        ohlcv_records.append(
            OHLCVPoint(
                timestamp=row["timestamp"],
                open=float(row.get("open", row.get("price", 0))),
                high=float(row.get("high", row.get("price", 0))),
                low=float(row.get("low", row.get("price", 0))),
                close=float(row.get("close", row.get("price", 0))),
                volume=float(row.get("volume", 0)),
            )
        )

    indicator_records = []
    for _, row in df.iterrows():
        indicator_records.append(
            IndicatorData(
                timestamp=row["timestamp"],
                price=float(row.get("close", row.get("price", 0))),
                sma_7=float(row["sma_7"]) if not np.isnan(row.get("sma_7", np.nan)) else None,
                sma_25=float(row["sma_25"]) if not np.isnan(row.get("sma_25", np.nan)) else None,
                sma_99=float(row["sma_99"]) if not np.isnan(row.get("sma_99", np.nan)) else None,
                ema_12=float(row["ema_12"]) if not np.isnan(row.get("ema_12", np.nan)) else None,
                ema_26=float(row["ema_26"]) if not np.isnan(row.get("ema_26", np.nan)) else None,
                rsi_14=float(row["rsi_14"]) if not np.isnan(row.get("rsi_14", np.nan)) else None,
                upper_band=float(row["upper_band"]) if not np.isnan(row.get("upper_band", np.nan)) else None,
                middle_band=float(row["middle_band"]) if not np.isnan(row.get("middle_band", np.nan)) else None,
                lower_band=float(row["lower_band"]) if not np.isnan(row.get("lower_band", np.nan)) else None,
                support=float(row["support"]) if not np.isnan(row.get("support", np.nan)) else None,
                resistance=float(row["resistance"]) if not np.isnan(row.get("resistance", np.nan)) else None,
            )
        )

    return HistoryResponse(
        ohlcv=ohlcv_records,
        indicators=indicator_records,
        total_points=len(ohlcv_records),
    )


@app.get("/api/predict", response_model=PredictionResponse)
async def get_prediction(days: int = 30, history_days: int = 180):
    """Price prediction with confidence intervals."""
    df = await _load_data(history_days)
    if df.empty:
        raise HTTPException(status_code=503, detail="No data available")

    close_series = df["close"].dropna()
    current_price = float(close_series.iloc[-1]) if not close_series.empty else 50000.0
    volatility = compute_volatility(close_series)

    predictions, support, resistance, trend = predict_future_prices(
        df, days_to_predict=days
    )

    rsi_values = df["rsi_14"].dropna().values
    current_rsi = float(rsi_values[-1]) if len(rsi_values) > 0 else 50
    risk = compute_risk_level(volatility, current_rsi)

    pred_points = [
        PredictionPoint(
            timestamp=p["timestamp"],
            predicted_price=p["predicted_price"],
            upper_bound=p["upper_bound"],
            lower_bound=p["lower_bound"],
            confidence=p["confidence"],
        )
        for p in predictions
    ]

    # Determine next support/resistance
    next_support = float(df["next_support"].dropna().iloc[-1]) if "next_support" in df.columns and not df["next_support"].dropna().empty else current_price * 0.9
    next_resistance = float(df["next_resistance"].dropna().iloc[-1]) if "next_resistance" in df.columns and not df["next_resistance"].dropna().empty else current_price * 1.1

    return PredictionResponse(
        current_price=current_price,
        predicted_trend=trend,
        prediction_days=days,
        predictions=pred_points,
        support_level=float(support),
        resistance_level=float(resistance),
        next_support=float(next_support),
        next_resistance=float(next_resistance),
        volatility=float(volatility),
        risk_level=risk,
        update_time=datetime.utcnow().isoformat() + "Z",
    )


@app.get("/api/predict/multi", response_model=MultiTimeframePredictionResponse)
async def get_multi_timeframe_predictions():
    """Multi-timeframe price predictions (1h, 4h, 1d)."""
    now = datetime.utcnow().isoformat() + "Z"

    # ── 1. 1-hour prediction ──
    try:
        df_1h = await get_hourly_btc_data(168)  # 7 days of hourly data
        if df_1h.empty:
            df_1h = generate_fallback_hourly_data(168)
    except Exception:
        df_1h = generate_fallback_hourly_data(168)

    if not df_1h.empty and len(df_1h) >= 20:
        close_series_1h = df_1h["close"].dropna()
        current_1h = float(close_series_1h.iloc[-1])
        vol_1h = compute_volatility(close_series_1h)

        preds_1h, sup_1h, res_1h, trend_1h = predict_future_prices_timeframe(
            df_1h, periods=24, timeframe='1h'
        )
        rsi_vals_1h = df_1h["rsi_14"].dropna().values
        rsi_1h = float(rsi_vals_1h[-1]) if len(rsi_vals_1h) > 0 else 50
        risk_1h = compute_risk_level(vol_1h, rsi_1h)
    else:
        preds_1h, sup_1h, res_1h, trend_1h = predict_future_prices_timeframe(
            pd.DataFrame(), periods=24, timeframe='1h'
        )
        current_1h = 50000.0
        vol_1h = 0.0
        risk_1h = "low"

    tf_1h = TimeframePrediction(
        timeframe='1h', label='1小时',
        current_price=current_1h, predicted_trend=trend_1h,
        prediction_periods=24,
        predictions=[PredictionPoint(**p) for p in preds_1h],
        support_level=float(sup_1h), resistance_level=float(res_1h),
        volatility=float(vol_1h), risk_level=risk_1h,
    )

    # ── 2. 4-hour prediction (使用 Binance 原生 4h K线) ──
    try:
        df_4h = await get_timeframe_data('4h', 30)
        if df_4h.empty:
            df_4h = generate_fallback_hourly_data(720)
            df_4h = aggregate_to_timeframe(df_4h, group_size=4, label='4h')
    except Exception:
        df_4h = generate_fallback_hourly_data(720)
        df_4h = aggregate_to_timeframe(df_4h, group_size=4, label='4h')

    if not df_4h.empty and len(df_4h) >= 20:
        close_series_4h = df_4h["close"].dropna()
        current_4h = float(close_series_4h.iloc[-1])
        vol_4h = compute_volatility(close_series_4h)

        preds_4h, sup_4h, res_4h, trend_4h = predict_future_prices_timeframe(
            df_4h, periods=24, timeframe='4h'
        )
        rsi_vals_4h = df_4h["rsi_14"].dropna().values
        rsi_4h = float(rsi_vals_4h[-1]) if len(rsi_vals_4h) > 0 else 50
        risk_4h = compute_risk_level(vol_4h, rsi_4h)
    else:
        preds_4h, sup_4h, res_4h, trend_4h = predict_future_prices_timeframe(
            pd.DataFrame(), periods=24, timeframe='4h'
        )
        current_4h = 50000.0
        vol_4h = 0.0
        risk_4h = "low"

    tf_4h = TimeframePrediction(
        timeframe='4h', label='4小时',
        current_price=current_4h, predicted_trend=trend_4h,
        prediction_periods=24,
        predictions=[PredictionPoint(**p) for p in preds_4h],
        support_level=float(sup_4h), resistance_level=float(res_4h),
        volatility=float(vol_4h), risk_level=risk_4h,
    )

    # ── 3. 1-day prediction (existing logic) ──
    df_1d = await _load_data(180)
    if df_1d.empty:
        df_1d = generate_fallback_data(180)

    close_1d = df_1d["close"].dropna()
    current_1d = float(close_1d.iloc[-1]) if not close_1d.empty else 50000.0
    vol_1d = compute_volatility(close_1d)

    preds_1d, sup_1d, res_1d, trend_1d = predict_future_prices(df_1d, days_to_predict=30)

    rsi_1d = float(df_1d["rsi_14"].dropna().values[-1]) if len(df_1d["rsi_14"].dropna().values) > 0 else 50
    risk_1d = compute_risk_level(vol_1d, rsi_1d)

    tf_1d = TimeframePrediction(
        timeframe='1d', label='1天',
        current_price=current_1d, predicted_trend=trend_1d,
        prediction_periods=30,
        predictions=[PredictionPoint(**p) for p in preds_1d],
        support_level=float(sup_1d), resistance_level=float(res_1d),
        volatility=float(vol_1d), risk_level=risk_1d,
    )

    return MultiTimeframePredictionResponse(
        timeframes=[tf_1h, tf_4h, tf_1d],
        update_time=now,
    )


@app.get("/api/backtest/predict", response_model=PredictionBacktestResponse)
async def get_prediction_backtest(timeframe: str = '1d', initial_capital: float = 10000.0):
    """Run backtest on predicted prices for a given timeframe."""
    now = datetime.utcnow().isoformat() + "Z"

    # First get the predictions for the requested timeframe
    multi = await get_multi_timeframe_predictions()
    tf_data = next((tf for tf in multi.timeframes if tf.timeframe == timeframe), None)

    if not tf_data or not tf_data.predictions:
        return PredictionBacktestResponse(
            timeframe=timeframe,
            initial_capital=initial_capital,
            final_capital=initial_capital,
            total_return_percent=0.0,
            total_trades=0,
            win_rate=0.0,
            max_drawdown_percent=0.0,
            sharpe_ratio=0.0,
            trades=[],
            equity_curve=[],
            update_time=now,
        )

    pred_dicts = [
        {
            "timestamp": p.timestamp,
            "predicted_price": p.predicted_price,
            "upper_bound": p.upper_bound,
            "lower_bound": p.lower_bound,
            "confidence": p.confidence,
        }
        for p in tf_data.predictions
    ]

    result = run_backtest_on_predictions(pred_dicts, initial_capital=initial_capital)

    trades = [
        TradeRecord(
            entry_time=t["entry_time"],
            exit_time=t["exit_time"],
            entry_price=t["entry_price"],
            exit_price=t["exit_price"],
            action=t["action"],
            pnl=t["pnl"],
            pnl_percent=t["pnl_percent"],
            reason=t["reason"],
        )
        for t in result.get("trades", [])
    ]

    equity = [
        PricePoint(timestamp=e["timestamp"], price=e["price"])
        for e in result.get("equity_curve", [])
    ]

    return PredictionBacktestResponse(
        timeframe=timeframe,
        initial_capital=result["initial_capital"],
        final_capital=result["final_capital"],
        total_return_percent=result["total_return_percent"],
        total_trades=result["total_trades"],
        win_rate=result["win_rate"],
        max_drawdown_percent=result["max_drawdown_percent"],
        sharpe_ratio=result["sharpe_ratio"],
        trades=trades,
        equity_curve=equity,
        update_time=now,
    )


@app.get("/api/backtest", response_model=BacktestResponse)
async def get_backtest(days: int = 180, initial_capital: float = 10000.0):
    """Run trend-following backtest with risk management.

    策略说明：
      - 入场：close > SMA-25 AND RSI < 60（趋势向上 + 非超买）
      - 出场：close < SMA-25 OR RSI > 70 OR 止损 -8%
      - 空仓期 100% 现金，下跌趋势不强行交易
      - 目标：胜率 ≥ 60%，最大回撤 ≤ 30%
    """
    df = await _load_data(min(days + 60, 720))  # extra data for indicator warmup
    if df.empty:
        raise HTTPException(status_code=503, detail="No data available")

    result = run_trend_backtest(df, initial_capital=initial_capital, days=days)

    trades = [
        TradeRecord(
            entry_time=t["entry_time"],
            exit_time=t["exit_time"],
            entry_price=t["entry_price"],
            exit_price=t["exit_price"],
            action=t["action"],
            pnl=t["pnl"],
            pnl_percent=t["pnl_percent"],
            reason=t["reason"],
        )
        for t in result["trades"]
    ]

    equity = [
        PricePoint(timestamp=e["timestamp"], price=e["price"])
        for e in result["equity_curve"]
    ]

    return BacktestResponse(
        initial_capital=result["initial_capital"],
        final_capital=result["final_capital"],
        total_return=result["total_return"],
        total_return_percent=result["total_return_percent"],
        total_trades=result["total_trades"],
        winning_trades=result["winning_trades"],
        losing_trades=result["losing_trades"],
        win_rate=result["win_rate"],
        max_drawdown=result["max_drawdown"],
        max_drawdown_percent=result["max_drawdown_percent"],
        sharpe_ratio=result["sharpe_ratio"],
        buy_hold_return_percent=result["buy_hold_return_percent"],
        strategy_beat_buy_hold=result["strategy_beat_buy_hold"],
        trades=trades,
        equity_curve=equity,
        backtest_days=result["backtest_days"],
        update_time=datetime.utcnow().isoformat() + "Z",
    )


@app.get("/api/alerts", response_model=AlertResponse)
async def get_alerts():
    """Current market alerts and warnings."""
    df = await _load_data(90)
    if df.empty:
        return AlertResponse(alerts=[], total_alerts=0, danger_count=0, warning_count=0, info_count=0)

    close_series = df["close"].dropna()
    current_price = float(close_series.iloc[-1]) if not close_series.empty else 50000.0
    volatility = compute_volatility(close_series)

    alert_list = get_alert_levels(df, current_price, volatility)

    danger = sum(1 for a in alert_list if a["level"] == "danger" or a["level"] == "critical")
    warning = sum(1 for a in alert_list if a["level"] == "warning")
    info = sum(1 for a in alert_list if a["level"] == "info")

    alerts = [
        AlertLevel(
            type=a["type"],
            level=a["level"],
            message=a["message"],
            current_value=a["current_value"],
            threshold_value=a["threshold_value"],
            timestamp=a["timestamp"],
        )
        for a in alert_list
    ]

    return AlertResponse(
        alerts=alerts,
        total_alerts=len(alerts),
        danger_count=danger,
        warning_count=warning,
        info_count=info,
    )


@app.get("/api/health")
async def health_check():
    """API health check."""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat() + "Z"}


PHASE_LABELS = {
    'bull_early': 'bull_early',
    'bull_mid': 'bull_mid',
    'bull_late': 'bull_late',
    'bear_early': 'bear_early',
    'bear_mid': 'bear_mid',
    'bear_late': 'bear_late',
}


@app.get("/api/btc/phase")
async def get_market_phase():
    """Detect current BTC market cycle phase."""
    df = await _load_data(180)
    if df.empty:
        return {"phase": "unknown", "label": "unknown", "description": "no data"}

    close_series = df["close"]
    rsi_series = df["rsi_14"]
    sma50_arr = close_series.rolling(window=50, min_periods=30).mean()

    i = len(df) - 1
    phase = detect_market_phase(close_series, sma50_arr, rsi_series, i)

    descriptions = {
        'bull_early': 'Bull market early stage - accumulation zone',
        'bull_mid': 'Bull market middle stage - strong trend',
        'bull_late': 'Bull market late stage - caution advised',
        'bear_early': 'Bear market early stage - trend reversal',
        'bear_mid': 'Bear market middle stage - decline phase',
        'bear_late': 'Bear market late stage - bottom fishing zone',
    }

    current_price = float(close_series.iloc[-1])
    sma50 = float(sma50_arr.iloc[-1])
    rsi = float(rsi_series.dropna().iloc[-1]) if not rsi_series.dropna().empty else 50

    return {
        "phase": phase,
        "description": descriptions.get(phase, ""),
        "current_price": current_price,
        "sma_50": round(sma50, 2) if not np.isnan(sma50) else None,
        "rsi_14": round(rsi, 1),
        "price_vs_sma50": round((current_price / sma50 - 1) * 100, 2) if sma50 and not np.isnan(sma50) else None,
        "update_time": datetime.utcnow().isoformat() + "Z",
    }


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
