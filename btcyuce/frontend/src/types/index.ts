/**
 * BTC 测试系统 —— 类型定义
 * 所有字段均标注了中文说明，配合 display.ts 可获取中文展示名
 */

/** BTC 价格点（权益曲线也复用此类型） */
export interface PricePoint {
  /** 时间戳 (ISO 8601) */
  timestamp: string
  /** 价格 (USD) */
  price: number
}

/** K线数据点 (OHLCV) */
export interface OHLCVPoint {
  /** 时间戳 (ISO 8601) */
  timestamp: string
  /** 开盘价 (USD) */
  open: number
  /** 最高价 (USD) */
  high: number
  /** 最低价 (USD) */
  low: number
  /** 收盘价 (USD) */
  close: number
  /** 成交量 (BTC) */
  volume: number
}

/** 技术指标值 */
export interface IndicatorData {
  /** 时间戳 (ISO 8601) */
  timestamp: string
  /** 价格 (USD) */
  price: number
  /** 简单移动均线 SMA-7 (7日) */
  sma_7: number | null
  /** 简单移动均线 SMA-25 (25日) */
  sma_25: number | null
  /** 简单移动均线 SMA-99 (99日) */
  sma_99: number | null
  /** 指数移动均线 EMA-12 (12日) */
  ema_12: number | null
  /** 指数移动均线 EMA-26 (26日) */
  ema_26: number | null
  /** 相对强弱指标 RSI-14 (14日) */
  rsi_14: number | null
  /** 布林带上轨 */
  upper_band: number | null
  /** 布林带中轨 */
  middle_band: number | null
  /** 布林带下轨 */
  lower_band: number | null
  /** 支撑位 */
  support: number | null
  /** 阻力位 */
  resistance: number | null
}

/** 当前价格接口返回值 */
export interface BtcPriceResponse {
  /** 当前 BTC 价格 (USD) */
  price: number
  /** 24小时涨跌额 (USD) */
  change_24h: number
  /** 24小时涨跌幅 (%) */
  change_percent_24h: number
  /** 24小时最高价 (USD) */
  high_24h: number
  /** 24小时最低价 (USD) */
  low_24h: number
  /** 数据更新时间 (ISO 8601) */
  update_time: string
}

/** 单个预测点 */
export interface PredictionPoint {
  /** 预测日期/时间 (ISO 8601) */
  timestamp: string
  /** 预测价格 (USD) */
  predicted_price: number
  /** 预测区间上限 (USD) */
  upper_bound: number
  /** 预测区间下限 (USD) */
  lower_bound: number
  /** 置信度 (0~1) */
  confidence: number
  /** 止损风险标记: true 表示预测跌幅超过 5% */
  stop_loss_risk?: boolean
}

/** 单个时间框架的预测数据 */
export interface TimeframePrediction {
  /** 时间框架标识, 如 '1h' / '4h' / '1d' */
  timeframe: string
  /** 中文标签, 如 '1小时' / '4小时' / '1天' */
  label: string
  /** 当前价格 (USD) */
  current_price: number
  /** 预测趋势: bullish(看涨) / bearish(看跌) / neutral(震荡) */
  predicted_trend: 'bullish' | 'bearish' | 'neutral'
  /** 预测期数（对应 timeftame 的个数） */
  prediction_periods: number
  /** 预测数据列表 */
  predictions: PredictionPoint[]
  /** 支撑位 */
  support_level: number
  /** 阻力位 */
  resistance_level: number
  /** 波动率 */
  volatility: number
  /** 风险等级 */
  risk_level: 'low' | 'medium' | 'high' | 'extreme'
}

/** 价格预测接口返回值（含多时间框架） */
export interface MultiTimeframePredictionResponse {
  /** 多时间框架预测列表 */
  timeframes: TimeframePrediction[]
  /** 数据更新时间 (ISO 8601) */
  update_time: string
}

/** 价格预测接口返回值（原单时间框架，兼容旧版） */
export interface PredictionResponse {
  /** 当前 BTC 价格 (USD) */
  current_price: number
  /** 预测趋势: bullish(看涨) / bearish(看跌) / neutral(震荡) */
  predicted_trend: 'bullish' | 'bearish' | 'neutral'
  /** 预测天数 */
  prediction_days: number
  /** 每日预测数据列表 */
  predictions: PredictionPoint[]
  /** 当前支撑位 (USD) */
  support_level: number
  /** 当前阻力位 (USD) */
  resistance_level: number
  /** 下一支撑位 (USD) */
  next_support: number
  /** 下一阻力位 (USD) */
  next_resistance: number
  /** 波动率 (0~1) */
  volatility: number
  /** 风险等级: low(低) / medium(中) / high(高) / extreme(极高) */
  risk_level: 'low' | 'medium' | 'high' | 'extreme'
  /** 数据更新时间 (ISO 8601) */
  update_time: string
}

/** 单笔交易记录 */
export interface TradeRecord {
  /** 入场时间 (ISO 8601) */
  entry_time: string
  /** 出场时间 (ISO 8601) */
  exit_time: string
  /** 入场价格 (USD) */
  entry_price: number
  /** 出场价格 (USD) */
  exit_price: number
  /** 操作方向: buy(做多) / sell(做空) */
  action: string
  /** 盈亏额 (USD) */
  pnl: number
  /** 盈亏率 (%) */
  pnl_percent: number
  /** 交易原因/信号说明 */
  reason: string
}

/** 策略回测接口返回值 */
export interface BacktestResponse {
  /** 初始资金 (USD) */
  initial_capital: number
  /** 最终权益 (USD) */
  final_capital: number
  /** 总收益额 (USD) */
  total_return: number
  /** 总收益率 (%) */
  total_return_percent: number
  /** 总交易次数 */
  total_trades: number
  /** 盈利交易次数 */
  winning_trades: number
  /** 亏损交易次数 */
  losing_trades: number
  /** 胜率 (%) */
  win_rate: number
  /** 最大回撤额 (USD) */
  max_drawdown: number
  /** 最大回撤率 (%) */
  max_drawdown_percent: number
  /** 夏普比率 */
  sharpe_ratio: number
  /** 买入持有策略收益率 (%) */
  buy_hold_return_percent: number
  /** 策略是否跑赢买入持有 */
  strategy_beat_buy_hold: boolean
  /** 交易记录列表 */
  trades: TradeRecord[]
  /** 权益曲线 (每日权益) */
  equity_curve: PricePoint[]
  /** 回测天数 */
  backtest_days: number
  /** 数据更新时间 (ISO 8601) */
  update_time: string
}

/** 基于预测价格的回测返回值 */
export interface PredictionBacktestResponse {
  /** 时间框架 */
  timeframe: string
  /** 初始资金 (USD) */
  initial_capital: number
  /** 最终权益 (USD) */
  final_capital: number
  /** 总收益率 (%) */
  total_return_percent: number
  /** 总交易次数 */
  total_trades: number
  /** 胜率 (%) */
  win_rate: number
  /** 最大回撤率 (%) */
  max_drawdown_percent: number
  /** 夏普比率 */
  sharpe_ratio: number
  /** 交易记录列表 */
  trades: TradeRecord[]
  /** 权益曲线 */
  equity_curve: PricePoint[]
  /** 数据更新时间 (ISO 8601) */
  update_time: string
}

/** 单条预警级别信息 */
export interface AlertLevel {
  /** 预警类型: price(价格) / rsi(RSI) / volatility(波动率) */
  type: string
  /** 严重级别: info(提示) / warning(警告) / danger(危险) / critical(严重) */
  level: 'info' | 'warning' | 'danger' | 'critical'
  /** 预警消息内容 */
  message: string
  /** 当前触发值 */
  current_value: number
  /** 阈值 */
  threshold_value: number
  /** 预警触发时间 (ISO 8601) */
  timestamp: string
}

/** 市场预警接口返回值 */
export interface AlertResponse {
  /** 预警列表 */
  alerts: AlertLevel[]
  /** 预警总数 */
  total_alerts: number
  /** 危险级别预警数 */
  danger_count: number
  /** 警告级别预警数 */
  warning_count: number
  /** 提示级别预警数 */
  info_count: number
}

/** 历史数据接口返回值 */
export interface HistoryResponse {
  /** K线数据 (OHLCV) 列表 */
  ohlcv: OHLCVPoint[]
  /** 技术指标数据列表 */
  indicators: IndicatorData[]
  /** 总数据点数 */
  total_points: number
}

/** 市场周期阶段接口返回值 */
export interface MarketPhaseResponse {
  /** 当前阶段: bull_early/mid/late, bear_early/mid/late */
  phase: string
  /** 阶段描述 */
  description: string
  /** 当前 BTC 价格 (USD) */
  current_price: number
  /** SMA-50 均线值 */
  sma_50: number | null
  /** RSI-14 */
  rsi_14: number
  /** 价格偏离 SMA-50 百分比 */
  price_vs_sma50: number | null
  /** 数据更新时间 */
  update_time: string
}
