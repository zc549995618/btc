"""
Prediction model and backtesting engine for BTC.

Uses linear regression on recent trend + technical indicators
to produce price forecasts with confidence intervals.
"""

import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------


def predict_future_prices(
    df: pd.DataFrame,
    days_to_predict: int = 30,
    confidence: float = 0.95,
) -> Tuple[List[Dict], float, float, str]:
    """
    Predict future BTC prices using:
      1. Linear regression on recent price trend
      2. Volatility-based confidence intervals
      3. Momentum adjustment from RSI

    Returns:
        predictions: list of dicts with timestamp, predicted_price, upper_bound, lower_bound
        support_level: nearest identified support
        resistance_level: nearest identified resistance
        trend: "bullish" | "bearish" | "neutral"
    """
    if df is None or df.empty or len(df) < 30:
        return _generate_fallback_predictions(
            days_to_predict, 50000.0
        )

    close = df["close"].dropna().values
    if len(close) < 20:
        return _generate_fallback_predictions(days_to_predict, close[-1] if len(close) > 0 else 50000.0)

    current_price = float(close[-1])

    # --- Trend estimation via linear regression on recent data ---
    # 使用 14 天回看（近2周），反映短期价格走势，减少长期趋势过度外推
    lookback = min(14, len(close))
    recent_close = close[-lookback:]
    X = np.arange(lookback).reshape(-1, 1)
    y = recent_close

    model = LinearRegression()
    model.fit(X, y)
    trend_slope = model.coef_[0]
    intercept = model.intercept_

    # --- Volatility estimate ---
    daily_returns = pd.Series(close).pct_change().dropna().values
    if len(daily_returns) > 0:
        daily_vol = float(np.std(daily_returns))
    else:
        daily_vol = 0.02

    # RSI momentum adjustment
    rsi_values = df["rsi_14"].dropna().values
    current_rsi = float(rsi_values[-1]) if len(rsi_values) > 0 else 50

    # Use RSI to adjust slope: overbought → slow down up-trend, oversold → slow down down-trend
    rsi_factor = 1.0
    if current_rsi > 70:
        rsi_factor = 0.7  # overbought, trend may reverse
    elif current_rsi < 30:
        rsi_factor = 1.3  # oversold, may bounce
    else:
        rsi_factor = 1.0 + (50 - current_rsi) / 500  # subtle adjustment

    adjusted_slope = trend_slope * rsi_factor
    last_price = float(model.predict([[lookback - 1]])[0])

    # --- Determine trend direction ---
    # Use 25-day SMA slope for medium-term trend
    sma_25 = df["sma_25"].dropna().values
    sma_trend = "neutral"
    if len(sma_25) > 5:
        sma_recent = sma_25[-5:]
        if sma_recent[-1] > sma_recent[0] * 1.01:
            sma_trend = "bullish"
        elif sma_recent[-1] < sma_recent[0] * 0.99:
            sma_trend = "bearish"

    # Short-term predicted direction from regression
    if adjusted_slope > 0:
        reg_trend = "bullish"
    elif adjusted_slope < 0:
        reg_trend = "bearish"
    else:
        reg_trend = "neutral"

    # Combine signals
    if reg_trend == sma_trend:
        trend = reg_trend
    elif reg_trend == "neutral":
        trend = sma_trend
    else:
        # Conflicting signals → neutral
        trend = "neutral"

    # --- Generate predictions with confidence bands ---
    z_score = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}.get(confidence, 1.96)
    predictions = []

    # Increasing uncertainty over time: widen bands
    base_uncertainty = daily_vol * last_price

    # 趋势衰减系数：越往远期预测，当前趋势的影响越小（均值回归）
    # 半衰期设为预测周期的一半，30天后斜率影响降低 ~86%
    half_life = max(days_to_predict * 0.5, 5)

    for i in range(days_to_predict):
        days_forward = i + 1

        # 趋势衰减: exp(-days_forward / half_life)
        # 短期（1-3天）趋势影响大，长期趋势影响逐渐归零
        decay = math.exp(-days_forward / half_life)
        predicted = last_price + adjusted_slope * days_forward * decay

        # 在不预测趋势时，价格趋向于当前价（均值回归）
        # 衰减后的预测向 current_price 靠拢
        mean_reversion_weight = 1.0 - decay
        predicted = predicted * decay + current_price * mean_reversion_weight

        # Uncertainty grows with sqrt(time)
        uncertainty = base_uncertainty * math.sqrt(days_forward) * z_score

        # Add additional uncertainty for longer horizons
        horizon_factor = 1.0 + (days_forward / days_to_predict) * 0.5
        uncertainty *= horizon_factor

        # 止损标记：预测价低于当前价 5% 以上
        stop_loss_risk = predicted < current_price * 0.95

        pred_dict = {
            "timestamp": (datetime.utcnow() + timedelta(days=days_forward)).isoformat() + "Z",
            "predicted_price": round(float(predicted), 2),
            "upper_bound": round(float(predicted + uncertainty), 2),
            "lower_bound": round(float(predicted - uncertainty), 2),
            "confidence": round(max(0, 1.0 - (days_forward / days_to_predict) * 0.3), 2),
            "stop_loss_risk": stop_loss_risk,
        }
        predictions.append(pred_dict)

    # --- Support / Resistance from indicators ---
    support = float(df["support"].dropna().iloc[-1]) if "support" in df.columns and not df["support"].dropna().empty else current_price * 0.95
    resistance = float(df["resistance"].dropna().iloc[-1]) if "resistance" in df.columns and not df["resistance"].dropna().empty else current_price * 1.05
    next_support = float(df["next_support"].dropna().iloc[-1]) if "next_support" in df.columns and not df["next_support"].dropna().empty else current_price * 0.9
    next_resistance = float(df["next_resistance"].dropna().iloc[-1]) if "next_resistance" in df.columns and not df["next_resistance"].dropna().empty else current_price * 1.1

    return predictions, float(support), float(resistance), trend


def _generate_fallback_predictions(
    days: int, current_price: float
) -> Tuple[List[Dict], float, float, str]:
    """Generate simple fallback predictions when data is insufficient."""
    predictions = []
    for i in range(days):
        noise = np.random.normal(0, current_price * 0.02)
        pred_price = current_price + noise * (i + 1) * 0.1

        stop_loss_risk = pred_price < current_price * 0.95
        predictions.append(
            {
                "timestamp": (datetime.utcnow() + timedelta(days=i + 1)).isoformat() + "Z",
                "predicted_price": round(float(pred_price), 2),
                "upper_bound": round(float(pred_price * 1.05), 2),
                "lower_bound": round(float(pred_price * 0.95), 2),
                "confidence": round(max(0, 1.0 - i / days * 0.3), 2),
                "stop_loss_risk": stop_loss_risk,
            }
        )
    return (
        predictions,
        current_price * 0.95,
        current_price * 1.05,
        "neutral",
    )


def _generate_fallback_predictions_timeframe(
    periods: int, current_price: float, timeframe: str = '1d'
) -> Tuple[List[Dict], float, float, str]:
    """Generate fallback predictions for any timeframe."""
    delta_map = {'1h': timedelta(hours=1), '4h': timedelta(hours=4), '1d': timedelta(days=1)}
    delta = delta_map.get(timeframe, timedelta(days=1))

    predictions = []
    for i in range(periods):
        noise = np.random.normal(0, current_price * 0.02)
        pred_price = current_price + noise * (i + 1) * 0.1
        ts = (datetime.utcnow() + delta * (i + 1)).isoformat() + "Z"
        stop_loss_risk = pred_price < current_price * 0.95
        predictions.append({
            "timestamp": ts,
            "predicted_price": round(float(pred_price), 2),
            "upper_bound": round(float(pred_price * 1.05), 2),
            "lower_bound": round(float(pred_price * 0.95), 2),
            "confidence": round(max(0, 1.0 - i / periods * 0.3), 2),
            "stop_loss_risk": stop_loss_risk,
        })
    return predictions, current_price * 0.95, current_price * 1.05, "neutral"


def predict_future_prices_timeframe(
    df: pd.DataFrame,
    periods: int = 30,
    confidence: float = 0.95,
    timeframe: str = '1d',
) -> Tuple[List[Dict], float, float, str]:
    """
    Predict future prices for any timeframe (1h, 4h, 1d).

    Uses the same linear regression + RSI adjustment logic as
    predict_future_prices, but adapted for the given timeframe:
      - lookback periods scaled by timeframe
      - volatility measured per period
      - confidence bands use sqrt(periods)
      - timestamps increment by timeframe delta
    """
    if df is None or df.empty or len(df) < 30:
        return _generate_fallback_predictions_timeframe(periods, 50000.0, timeframe)

    close = df["close"].dropna().values
    if len(close) < 20:
        return _generate_fallback_predictions_timeframe(periods, close[-1] if len(close) > 0 else 50000.0, timeframe)

    current_price = float(close[-1])

    # --- Trend estimation via linear regression on recent data ---
    # 使用 14 周期回看（近2周），反映短期走势
    lookback = min(14, len(close))
    recent_close = close[-lookback:]
    X = np.arange(lookback).reshape(-1, 1)
    y = recent_close

    model = LinearRegression()
    model.fit(X, y)
    trend_slope = model.coef_[0]
    last_price = float(model.predict([[lookback - 1]])[0])

    # --- Volatility estimate ---
    returns = pd.Series(close).pct_change().dropna().values
    period_vol = float(np.std(returns)) if len(returns) > 0 else 0.02

    # RSI momentum adjustment
    rsi_values = df["rsi_14"].dropna().values
    current_rsi = float(rsi_values[-1]) if len(rsi_values) > 0 else 50

    rsi_factor = 1.0
    if current_rsi > 70:
        rsi_factor = 0.7
    elif current_rsi < 30:
        rsi_factor = 1.3
    else:
        rsi_factor = 1.0 + (50 - current_rsi) / 500

    adjusted_slope = trend_slope * rsi_factor

    # --- Determine trend direction ---
    sma_trend = "neutral"
    sma_values = df["sma_25"].dropna().values
    if len(sma_values) > 5:
        sma_recent = sma_values[-5:]
        if sma_recent[-1] > sma_recent[0] * 1.01:
            sma_trend = "bullish"
        elif sma_recent[-1] < sma_recent[0] * 0.99:
            sma_trend = "bearish"

    reg_trend = "bullish" if adjusted_slope > 0 else "bearish" if adjusted_slope < 0 else "neutral"

    if reg_trend == sma_trend:
        trend = reg_trend
    elif reg_trend == "neutral":
        trend = sma_trend
    else:
        trend = "neutral"

    # --- Generate predictions ---
    z_score = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}.get(confidence, 1.96)
    delta_map = {'1h': timedelta(hours=1), '4h': timedelta(hours=4), '1d': timedelta(days=1)}
    delta = delta_map.get(timeframe, timedelta(days=1))

    base_uncertainty = period_vol * last_price
    predictions = []

    # 趋势衰减半衰期
    half_life = max(periods * 0.5, 5)

    for i in range(periods):
        periods_forward = i + 1
        decay = math.exp(-periods_forward / half_life)
        predicted = last_price + adjusted_slope * periods_forward * decay
        mean_reversion_weight = 1.0 - decay
        predicted = predicted * decay + current_price * mean_reversion_weight

        uncertainty = base_uncertainty * math.sqrt(periods_forward) * z_score
        horizon_factor = 1.0 + (periods_forward / periods) * 0.5
        uncertainty *= horizon_factor

        # 止损标记：预测价低于当前价 5% 以上
        stop_loss_risk = predicted < current_price * 0.95

        predictions.append({
            "timestamp": (datetime.utcnow() + delta * periods_forward).isoformat() + "Z",
            "predicted_price": round(float(predicted), 2),
            "upper_bound": round(float(predicted + uncertainty), 2),
            "lower_bound": round(float(predicted - uncertainty), 2),
            "confidence": round(max(0, 1.0 - (periods_forward / periods) * 0.3), 2),
            "stop_loss_risk": stop_loss_risk,
        })

    # Support/Resistance from df
    support = float(df["support"].dropna().iloc[-1]) if "support" in df.columns and not df["support"].dropna().empty else current_price * 0.95
    resistance = float(df["resistance"].dropna().iloc[-1]) if "resistance" in df.columns and not df["resistance"].dropna().empty else current_price * 1.05

    return predictions, float(support), float(resistance), trend


# ---------------------------------------------------------------------------
# Backtesting
# ---------------------------------------------------------------------------


def run_backtest(
    df: pd.DataFrame,
    initial_capital: float = 10000.0,
    days: int = 180,
) -> Dict:
    """
    Simple backtesting engine using MA crossover + RSI confirmation.

    Strategy:
      - Buy when SMA_7 crosses above SMA_25 AND RSI < 70
      - Sell when SMA_7 crosses below SMA_25 OR RSI > 75
      - Always hold position when not in trade (long-only)
    """
    if df.empty or len(df) < 50:
        return _empty_backtest_result(initial_capital, days)

    df = df.tail(days).copy().reset_index(drop=True)
    if len(df) < 30:
        return _empty_backtest_result(initial_capital, days)

    close = df["close"].values
    sma7 = df["sma_7"].values
    sma25 = df["sma_25"].values
    rsi = df["rsi_14"].values

    # Trade state
    in_position = False
    entry_price = 0.0
    entry_time = ""
    entry_index = 0

    capital = initial_capital
    btc_held = 0.0
    trades = []
    equity_curve = []

    # Track buy-and-hold for comparison
    bh_btc = initial_capital / close[0]

    for i in range(1, len(df)):
        ts = df["timestamp"].iloc[i]
        price = close[i]

        # --- Entry signal: SMA7 crosses above SMA25 + RSI not overbought ---
        buy_signal = (
            sma7[i] is not None
            and sma25[i] is not None
            and sma7[i - 1] is not None
            and sma25[i - 1] is not None
            and not np.isnan(sma7[i])
            and not np.isnan(sma25[i])
            and not np.isnan(sma7[i - 1])
            and not np.isnan(sma25[i - 1])
            and sma7[i - 1] <= sma25[i - 1]
            and sma7[i] > sma25[i]
            and (rsi[i] is None or np.isnan(rsi[i]) or rsi[i] < 70)
        )

        # --- Exit signal: SMA7 crosses below SMA25 OR RSI overbought ---
        sell_signal = (
            sma7[i] is not None
            and sma25[i] is not None
            and sma7[i - 1] is not None
            and sma25[i - 1] is not None
            and not np.isnan(sma7[i])
            and not np.isnan(sma25[i])
            and not np.isnan(sma7[i - 1])
            and not np.isnan(sma25[i - 1])
            and sma7[i - 1] >= sma25[i - 1]
            and sma7[i] < sma25[i]
        )
        rsi_exit = rsi[i] is not None and not np.isnan(rsi[i]) and rsi[i] > 75

        # --- Execute ---
        if buy_signal and not in_position:
            btc_held = capital / price
            entry_price = price
            entry_time = ts
            entry_index = i
            in_position = True
            capital = 0.0

        elif (sell_signal or rsi_exit) and in_position and price > 0:
            exit_price = price
            pnl = (exit_price - entry_price) * btc_held
            pnl_pct = (exit_price / entry_price - 1) * 100
            capital = btc_held * exit_price
            btc_held = 0.0

            reason = "SMA cross"
            if rsi_exit:
                reason = "RSI overbought"
            if sell_signal and rsi_exit:
                reason = "SMA cross + RSI"

            trades.append(
                {
                    "entry_time": entry_time,
                    "exit_time": ts,
                    "entry_price": round(entry_price, 2),
                    "exit_price": round(exit_price, 2),
                    "action": "buy" if pnl >= 0 else "sell",
                    "pnl": round(pnl, 2),
                    "pnl_percent": round(pnl_pct, 2),
                    "reason": reason,
                }
            )
            in_position = False

        # Record equity
        current_equity = capital + btc_held * price
        equity_curve.append(
            {"timestamp": ts, "price": round(current_equity, 2)}
        )

    # Close any open position at last price
    if in_position and len(df) > 0:
        final_price = close[-1]
        pnl = (final_price - entry_price) * btc_held
        pnl_pct = (final_price / entry_price - 1) * 100
        capital = btc_held * final_price
        btc_held = 0.0
        trades.append(
            {
                "entry_time": entry_time,
                "exit_time": df["timestamp"].iloc[-1],
                "entry_price": round(entry_price, 2),
                "exit_price": round(final_price, 2),
                "action": "buy" if pnl >= 0 else "sell",
                "pnl": round(pnl, 2),
                "pnl_percent": round(pnl_pct, 2),
                "reason": "End of period",
            }
        )

    final_capital = capital + btc_held * close[-1]
    total_return = final_capital - initial_capital
    total_return_pct = (final_capital / initial_capital - 1) * 100

    # Trade statistics
    total_trades = len(trades)
    winning_trades = sum(1 for t in trades if t["pnl"] > 0)
    losing_trades = sum(1 for t in trades if t["pnl"] <= 0)
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

    # Max drawdown
    peak = -float("inf")
    max_dd = 0
    max_dd_pct = 0
    for eq in equity_curve:
        val = eq["price"]
        if val > peak:
            peak = val
        dd = peak - val
        dd_pct = (dd / peak * 100) if peak > 0 else 0
        if dd > max_dd:
            max_dd = dd
            max_dd_pct = dd_pct

    # Sharpe ratio (assuming daily equity curve)
    if len(equity_curve) > 1:
        eq_values = [e["price"] for e in equity_curve]
        eq_returns = pd.Series(eq_values).pct_change().dropna().values
        if len(eq_returns) > 0 and np.std(eq_returns) > 0:
            sharpe = (np.mean(eq_returns) / np.std(eq_returns)) * math.sqrt(365)
        else:
            sharpe = 0.0
    else:
        sharpe = 0.0

    # Buy-and-hold comparison
    bh_final = bh_btc * close[-1] if len(close) > 0 else initial_capital
    bh_return_pct = (bh_final / initial_capital - 1) * 100

    return {
        "initial_capital": initial_capital,
        "final_capital": round(final_capital, 2),
        "total_return": round(total_return, 2),
        "total_return_percent": round(total_return_pct, 2),
        "total_trades": total_trades,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate": round(win_rate, 2),
        "max_drawdown": round(max_dd, 2),
        "max_drawdown_percent": round(max_dd_pct, 2),
        "sharpe_ratio": round(sharpe, 3),
        "buy_hold_return_percent": round(bh_return_pct, 2),
        "strategy_beat_buy_hold": total_return_pct > bh_return_pct,
        "trades": trades,
        "equity_curve": equity_curve,
        "backtest_days": min(days, len(df)),
    }


def detect_market_phase(close_series, sma50_series, rsi_series, i):
    """Detect market phase: bull_early/mid/late or bear_early/mid/late"""
    if i < 50:
        return "bull_mid"
    try:
        price = float(close_series[i])
        sma50 = float(sma50_series[i])
        if np.isnan(sma50): return "bull_mid"
        rsi_val = float(rsi_series[i])
        if np.isnan(rsi_val): rsi_val = 50
    except (IndexError, TypeError, ValueError):
        return "bull_mid"
    dist = (price / sma50 - 1) * 100
    if i >= 15:
        try:
            prev = float(sma50_series[i-15])
            slope = (sma50 / prev - 1) * 100 if prev > 0 else 0.0
        except: slope = 0.0
    else: slope = 0.0
    if price > sma50:
        if slope > 0.3 and dist < 6 and rsi_val < 65: return "bull_early"
        elif slope > -0.2 and 2 <= dist < 18 and 40 <= rsi_val <= 72: return "bull_mid"
        else: return "bull_late"
    else:
        if slope > -0.5 and dist > -8 and rsi_val > 35: return "bear_early"
        elif slope < -0.2 and dist <= -3 and rsi_val < 55: return "bear_mid"
        else: return "bear_late"


def run_trend_backtest(df, initial_capital=10000.0, days=360):
    """Full-cycle backtest: long in bull, short in bear, phase-aware sizing."""
    if df.empty or len(df) < 50: return _empty_backtest_result(initial_capital, days)
    df = df.tail(days).copy().reset_index(drop=True)
    if len(df) < 30: return _empty_backtest_result(initial_capital, days)

    cs = df["close"]; c = cs.values; ts = df["timestamp"].values
    rsi = df["rsi_14"].values
    sma50_arr = cs.rolling(window=50, min_periods=30).mean().values
    h20 = cs.rolling(window=20, min_periods=10).max().values
    l20 = cs.rolling(window=20, min_periods=10).min().values
    ret = cs.pct_change().dropna()

    cap = float(initial_capital); cash = cap; btc = 0.0; short_inv = 0.0
    in_long = False; in_short = False; ep = 0.0; et = ""
    last_trade_d = -999; trades = []; eq = []
    bh_btc = initial_capital / c[0]; stopped = False

    for i in range(1, len(df)):
        p = c[i]; t = ts[i]
        hv = h20[i]; lv = l20[i]; r = rsi[i] if not np.isnan(rsi[i]) else 50
        dp = 1.0 - (p / hv) if not np.isnan(hv) and hv > 0 else 0
        bp = (p / lv - 1) if not np.isnan(lv) and lv > 0 else 0
        ds = i - last_trade_d
        phase = detect_market_phase(cs, pd.Series(sma50_arr), pd.Series(rsi), i)

        # Phase params
        if phase.startswith("bull"):
            if "early" in phase: lp, lw, tp_p, sl_p = 0.20, 0.05, 0.12, 0.10
            elif "mid" in phase: lp, lw, tp_p, sl_p = 0.15, 0.03, 0.10, 0.10
            else: lp, lw, tp_p, sl_p = 0.08, 0.02, 0.06, 0.08
        else:
            if "early" in phase: lp, lw, tp_p, sl_p = 0.02, 0.01, 0.04, 0.04
            elif "mid" in phase: lp, lw, tp_p, sl_p = 0.01, 0.01, 0.04, 0.04
            else: lp, lw, tp_p, sl_p = 0.03, 0.02, 0.06, 0.05

        # Daily equity
        if in_long: te = cash + btc * p
        elif in_short: te = cash + short_inv * (1 - p / ep)
        else: te = cap
        tr = (te - initial_capital) / initial_capital

        # Portfolio stops
        if tr >= 0.50 and (in_long or in_short):
            nc = cash + btc * p if in_long else cash + short_inv * (1 - p / ep)
            trades.append(dict(entry_time=et,exit_time=t,entry_price=round(ep,2),exit_price=round(p,2),action="close",pnl=round(nc-cap,2),pnl_percent=round((tr)*100,2),reason="ACCT_TP_50"))
            cap=nc; cash=nc; btc=0.0; short_inv=0.0; in_long=False; in_short=False; stopped=True
        if tr <= -0.20 and (in_long or in_short):
            nc = cash + btc * p if in_long else cash + short_inv * (1 - p / ep)
            trades.append(dict(entry_time=et,exit_time=t,entry_price=round(ep,2),exit_price=round(p,2),action="close",pnl=round(nc-cap,2),pnl_percent=round((tr)*100,2),reason="ACCT_SL_20"))
            cap=nc; cash=nc; btc=0.0; short_inv=0.0; in_long=False; in_short=False; stopped=True
        if stopped: eq.append({"timestamp":t,"price":round(te,2)}); continue

        # Exit LONG
        if in_long and btc > 0:
            sl_hit = p <= ep * (1 - sl_p); tp_hit = p >= ep * (1 + tp_p)
            if tp_hit or sl_hit:
                nc = cash + btc * p; pp = (p/ep-1)*100
                trades.append(dict(entry_time=et,exit_time=t,entry_price=round(ep,2),exit_price=round(p,2),action="buy",pnl=round(nc-cap,2),pnl_percent=round(pp,2),reason=f"L_{'TP'+str(round(pp,1))+'%' if tp_hit else 'SL'+str(round(pp,1))+'%'}"))
                cap=nc; cash=nc; btc=0.0; in_long=False; last_trade_d=i

        # Exit SHORT
        if in_short and short_inv > 0:
            short_tp = p <= ep * 0.96; short_sl = p >= ep * 1.04
            if short_tp or short_sl:
                spnl = short_inv * (1 - p / ep)
                nc = cash + spnl; pp = (ep/p-1)*100
                trades.append(dict(entry_time=et,exit_time=t,entry_price=round(ep,2),exit_price=round(p,2),action="sell",pnl=round(spnl,2),pnl_percent=round(pp,2),reason=f"S_{'TP'+str(round(pp,1))+'%' if short_tp else 'SL'+str(round(abs(pp),1))+'%'}"))
                cap=nc; cash=nc; short_inv=0.0; in_short=False; last_trade_d=i

        # Entry
        if not in_long and not in_short:
            vr = 1.0
            if len(ret) > 30:
                rv = ret.tail(20).std(); mv = ret.tail(60).std(); vr = rv/mv if mv > 0 else 1.0
            sa_long = dp >= 0.05 and r < (55 if phase.startswith("bull") else 40)
            sb_long = ds >= 7
            if vr > 2.0 and dp > 0.10: use_lp = min(lp*2, 0.30); ec = cap*2
            elif vr > 1.5: use_lp = min(lp*1.5, 0.30); ec = cap
            else: use_lp = lp; ec = cap
            if sb_long and not sa_long: use_lp = min(lw, use_lp)

            is_bear = phase.startswith("bear")
            sa_short = is_bear and bp >= 0.05 and r > 45

            if sa_short and p > 0:
                si = cap * 0.03
                if si > 0:
                    short_inv = si; ep = p; et = t; in_short = True
                    cash = cap + si  # original cap + short sale proceeds
                    last_trade_d = i
            elif (sa_long or sb_long) and p > 0 and use_lp > 0:
                inv = ec * use_lp
                if inv > 0:
                    btc = inv / p; ep = p; et = t; in_long = True
                    cash = cap - inv; last_trade_d = i

        # Record equity
        if in_long: de = cash + btc * p
        elif in_short: de = cash + short_inv * (1 - p / ep)
        else: de = cap
        eq.append({"timestamp": t, "price": round(float(de), 2)})

    # Close remaining
    if in_long and btc > 0 and len(df) > 0:
        fp = c[-1]; nc = cash + btc * fp
        trades.append(dict(entry_time=et,exit_time=ts[-1],entry_price=round(ep,2),exit_price=round(fp,2),action="sell",pnl=round(nc-cap,2),pnl_percent=round((fp/ep-1)*100,2),reason="EOP_L"))
        cap = nc; cash = nc; btc = 0.0
    if in_short and short_inv > 0 and len(df) > 0:
        fp = c[-1]; spnl = short_inv * (1 - fp / ep); nc = cash + spnl
        trades.append(dict(entry_time=et,exit_time=ts[-1],entry_price=round(ep,2),exit_price=round(fp,2),action="close",pnl=round(spnl,2),pnl_percent=round((ep/fp-1)*100,2),reason="EOP_S"))
        cap = nc; cash = nc; short_inv = 0.0

    fc = cap; tpr = (fc - initial_capital) / initial_capital * 100
    tt = len(trades); wt = sum(1 for t in trades if t["pnl"] > 0)
    wr = (wt / tt * 100) if tt > 0 else 0
    pk = -float("inf"); md = 0
    for e in eq:
        v = e["price"]
        if v > pk: pk = v
        d = ((pk - v) / pk * 100) if pk > 0 else 0
        if d > md: md = d
    sh = 0.0
    if len(eq) > 1:
        ev = [e["price"] for e in eq]; er = pd.Series(ev).pct_change().dropna().values
        if len(er) > 0 and np.std(er) > 0: sh = (np.mean(er) / np.std(er)) * math.sqrt(365)
    bf = bh_btc * c[-1] if len(c) > 0 else initial_capital; br = (bf / initial_capital - 1) * 100
    return {"initial_capital": initial_capital, "final_capital": round(fc, 2), "total_return": round(fc - initial_capital, 2), "total_return_percent": round(tpr, 2), "total_trades": tt, "winning_trades": wt, "losing_trades": tt - wt, "win_rate": round(wr, 2), "max_drawdown": round(md/100*pk if pk>0 else 0,2), "max_drawdown_percent": round(md, 2), "sharpe_ratio": round(sh, 3), "buy_hold_return_percent": round(br, 2), "strategy_beat_buy_hold": tpr > br, "trades": trades, "equity_curve": eq, "backtest_days": min(days, len(df))}

def run_backtest_on_predictions(
    predictions: List[Dict],
    initial_capital: float = 10000.0,
) -> Dict:
    """
    Run a backtest simulation on a predicted price series.

    Uses the same MA crossover strategy as run_backtest() but operates
    on the predicted price sequence instead of historical data.
    Since predicted prices don't have SMA/RSI, we compute them on the fly
    from the predicted price series.

    Strategy:
      - Buy when price is above a rolling SMA (trend up)
      - Sell when price is below a rolling SMA (trend down)
      - Simplified: buy at predicted low, sell at predicted high
    """
    if not predictions or len(predictions) < 10:
        return _empty_backtest_result_simple(initial_capital)

    n = len(predictions)
    prices = np.array([p["predicted_price"] for p in predictions])
    timestamps = [p["timestamp"] for p in predictions]

    # Compute simple moving averages on the predicted prices
    sma_short = pd.Series(prices).rolling(window=max(3, n // 8), min_periods=1).mean().values
    sma_long = pd.Series(prices).rolling(window=max(5, n // 4), min_periods=1).mean().values

    # Trade state
    in_position = False
    entry_price = 0.0
    entry_time = ""
    capital = initial_capital
    btc_held = 0.0
    trades = []
    equity_curve = []

    bh_btc = initial_capital / prices[0]

    for i in range(1, n):
        price = prices[i]
        ts = timestamps[i]

        buy_signal = (
            not np.isnan(sma_short[i]) and not np.isnan(sma_long[i])
            and not np.isnan(sma_short[i - 1]) and not np.isnan(sma_long[i - 1])
            and sma_short[i - 1] <= sma_long[i - 1] and sma_short[i] > sma_long[i]
        )
        sell_signal = (
            not np.isnan(sma_short[i]) and not np.isnan(sma_long[i])
            and not np.isnan(sma_short[i - 1]) and not np.isnan(sma_long[i - 1])
            and sma_short[i - 1] >= sma_long[i - 1] and sma_short[i] < sma_long[i]
        )

        if buy_signal and not in_position and price > 0:
            btc_held = capital / price
            entry_price = price
            entry_time = ts
            in_position = True
            capital = 0.0

        elif sell_signal and in_position and price > 0:
            pnl = (price - entry_price) * btc_held
            pnl_pct = (price / entry_price - 1) * 100
            capital = btc_held * price
            btc_held = 0.0
            trades.append({
                "entry_time": entry_time,
                "exit_time": ts,
                "entry_price": round(entry_price, 2),
                "exit_price": round(price, 2),
                "action": "buy" if pnl >= 0 else "sell",
                "pnl": round(pnl, 2),
                "pnl_percent": round(pnl_pct, 2),
                "reason": "MA cross strategy",
            })
            in_position = False

        current_equity = capital + btc_held * price
        equity_curve.append({"timestamp": ts, "price": round(current_equity, 2)})

    # Close any open position
    if in_position and n > 0:
        final_price = prices[-1]
        pnl = (final_price - entry_price) * btc_held
        pnl_pct = (final_price / entry_price - 1) * 100
        capital = btc_held * final_price
        trades.append({
            "entry_time": entry_time,
            "exit_time": timestamps[-1],
            "entry_price": round(entry_price, 2),
            "exit_price": round(final_price, 2),
            "action": "buy" if pnl >= 0 else "sell",
            "pnl": round(pnl, 2),
            "pnl_percent": round(pnl_pct, 2),
            "reason": "End of prediction period",
        })

    final_capital = capital + btc_held * prices[-1]
    total_return_pct = (final_capital / initial_capital - 1) * 100
    total_trades = len(trades)
    winning_trades = sum(1 for t in trades if t["pnl"] > 0)
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

    # Max drawdown
    peak = -float("inf")
    max_dd_pct = 0
    for eq in equity_curve:
        val = eq["price"]
        if val > peak:
            peak = val
        dd_pct = ((peak - val) / peak * 100) if peak > 0 else 0
        if dd_pct > max_dd_pct:
            max_dd_pct = dd_pct

    # Sharpe ratio
    if len(equity_curve) > 1:
        eq_values = [e["price"] for e in equity_curve]
        eq_returns = pd.Series(eq_values).pct_change().dropna().values
        sharpe = (np.mean(eq_returns) / np.std(eq_returns) * math.sqrt(365)) if len(eq_returns) > 0 and np.std(eq_returns) > 0 else 0.0
    else:
        sharpe = 0.0

    return {
        "initial_capital": initial_capital,
        "final_capital": round(final_capital, 2),
        "total_return": round(final_capital - initial_capital, 2),
        "total_return_percent": round(total_return_pct, 2),
        "total_trades": total_trades,
        "winning_trades": winning_trades,
        "losing_trades": total_trades - winning_trades,
        "win_rate": round(win_rate, 2),
        "max_drawdown": round(peak - min(eq["price"] for eq in equity_curve) if equity_curve else 0, 2),
        "max_drawdown_percent": round(max_dd_pct, 2),
        "sharpe_ratio": round(sharpe, 3),
        "buy_hold_return_percent": round((bh_btc * prices[-1] / initial_capital - 1) * 100, 2),
        "strategy_beat_buy_hold": total_return_pct > ((bh_btc * prices[-1] / initial_capital - 1) * 100),
        "trades": trades,
        "equity_curve": equity_curve,
        "backtest_days": n,
    }


def _empty_backtest_result_simple(initial_capital: float) -> Dict:
    """Empty backtest result for prediction-based backtest."""
    return {
        "initial_capital": initial_capital,
        "final_capital": initial_capital,
        "total_return": 0,
        "total_return_percent": 0,
        "total_trades": 0,
        "winning_trades": 0,
        "losing_trades": 0,
        "win_rate": 0,
        "max_drawdown": 0,
        "max_drawdown_percent": 0,
        "sharpe_ratio": 0,
        "buy_hold_return_percent": 0,
        "strategy_beat_buy_hold": False,
        "trades": [],
        "equity_curve": [],
        "backtest_days": 0,
    }


# ---------------------------------------------------------------------------
# Alerts / Risk
# ---------------------------------------------------------------------------


def get_alert_levels(
    df: pd.DataFrame,
    current_price: float,
    volatility: float,
) -> List[Dict]:
    """
    Compute current alert levels based on:
      - Price vs Support/Resistance
      - RSI extremes
      - Volatility spikes
    """
    alerts = []
    now = datetime.utcnow().isoformat() + "Z"

    if df.empty:
        return alerts

    # --- Price relative to support/resistance ---
    support = float(df["support"].dropna().iloc[-1]) if "support" in df.columns and not df["support"].dropna().empty else current_price * 0.95
    resistance = float(df["resistance"].dropna().iloc[-1]) if "resistance" in df.columns and not df["resistance"].dropna().empty else current_price * 1.05

    dist_to_support = (current_price - support) / current_price * 100
    dist_to_resistance = (resistance - current_price) / current_price * 100

    if dist_to_support < 1:
        alerts.append(
            {
                "type": "price",
                "level": "danger",
                "message": f"Price near support level! Current: ${current_price:,.0f}, Support: ${support:,.0f}",
                "current_value": current_price,
                "threshold_value": support,
                "timestamp": now,
            }
        )
    elif dist_to_support < 3:
        alerts.append(
            {
                "type": "price",
                "level": "warning",
                "message": f"Approaching support level. Distance: {dist_to_support:.1f}%",
                "current_value": current_price,
                "threshold_value": support,
                "timestamp": now,
            }
        )

    if dist_to_resistance < 1:
        alerts.append(
            {
                "type": "price",
                "level": "danger",
                "message": f"Price near resistance level! Current: ${current_price:,.0f}, Resistance: ${resistance:,.0f}",
                "current_value": current_price,
                "threshold_value": resistance,
                "timestamp": now,
            }
        )
    elif dist_to_resistance < 3:
        alerts.append(
            {
                "type": "price",
                "level": "warning",
                "message": f"Approaching resistance level. Distance: {dist_to_resistance:.1f}%",
                "current_value": current_price,
                "threshold_value": resistance,
                "timestamp": now,
            }
        )

    # --- RSI extremes ---
    rsi_values = df["rsi_14"].dropna().values
    if len(rsi_values) > 0:
        current_rsi = float(rsi_values[-1])
        if current_rsi > 80:
            alerts.append(
                {
                    "type": "rsi",
                    "level": "danger",
                    "message": f"RSI extremely overbought: {current_rsi:.1f}. Possible reversal imminent.",
                    "current_value": current_rsi,
                    "threshold_value": 80,
                    "timestamp": now,
                }
            )
        elif current_rsi > 70:
            alerts.append(
                {
                    "type": "rsi",
                    "level": "warning",
                    "message": f"RSI overbought: {current_rsi:.1f}. Caution advised.",
                    "current_value": current_rsi,
                    "threshold_value": 70,
                    "timestamp": now,
                }
            )
        elif current_rsi < 20:
            alerts.append(
                {
                    "type": "rsi",
                    "level": "danger",
                    "message": f"RSI extremely oversold: {current_rsi:.1f}. Possible bounce imminent.",
                    "current_value": current_rsi,
                    "threshold_value": 20,
                    "timestamp": now,
                }
            )
        elif current_rsi < 30:
            alerts.append(
                {
                    "type": "rsi",
                    "level": "warning",
                    "message": f"RSI oversold: {current_rsi:.1f}. Potential buying opportunity.",
                    "current_value": current_rsi,
                    "threshold_value": 30,
                    "timestamp": now,
                }
            )

    # --- Volatility ---
    if volatility > 0.8:
        alerts.append(
            {
                "type": "volatility",
                "level": "critical",
                "message": f"Extreme volatility detected: {volatility*100:.1f}% daily. High risk environment.",
                "current_value": round(volatility * 100, 2),
                "threshold_value": 80,
                "timestamp": now,
            }
        )
    elif volatility > 0.6:
        alerts.append(
            {
                "type": "volatility",
                "level": "danger",
                "message": f"High volatility: {volatility*100:.1f}% daily. Increased risk.",
                "current_value": round(volatility * 100, 2),
                "threshold_value": 60,
                "timestamp": now,
            }
        )
    elif volatility > 0.4:
        alerts.append(
            {
                "type": "volatility",
                "level": "warning",
                "message": f"Elevated volatility: {volatility*100:.1f}% daily.",
                "current_value": round(volatility * 100, 2),
                "threshold_value": 40,
                "timestamp": now,
            }
        )

    return alerts


def compute_risk_level(volatility: float, rsi: float) -> str:
    """Overall risk assessment."""
    risk_score = 0
    if volatility > 0.6:
        risk_score += 3
    elif volatility > 0.4:
        risk_score += 2
    elif volatility > 0.25:
        risk_score += 1

    if rsi > 80 or rsi < 20:
        risk_score += 3
    elif rsi > 70 or rsi < 30:
        risk_score += 2
    elif rsi > 60 or rsi < 40:
        risk_score += 1

    if risk_score >= 5:
        return "extreme"
    elif risk_score >= 3:
        return "high"
    elif risk_score >= 2:
        return "medium"
    return "low"
