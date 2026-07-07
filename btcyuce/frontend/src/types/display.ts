/**
 * 参数字段 → 中文展示名映射表
 * 用于统一显示所有数据字段的中文标签
 */

/** 通用字段映射 */
export const fieldLabels: Record<string, string> = {
  // ── 时间相关 ──
  timestamp: '时间戳',

  // ── 价格相关 ──
  price: '价格',
  current_price: '当前价格',
  predicted_price: '预测价格',
  entry_price: '入场价格',
  exit_price: '出场价格',
  open: '开盘价',
  high: '最高价',
  low: '最低价',
  close: '收盘价',

  // ── 成交量 ──
  volume: '成交量',

  // ── 均线 ──
  sma_7: '简单移动均线(7日)',
  sma_25: '简单移动均线(25日)',
  sma_99: '简单移动均线(99日)',
  ema_12: '指数移动均线(12日)',
  ema_26: '指数移动均线(26日)',

  // ── RSI ──
  rsi_14: '相对强弱指标(14日)',

  // ── 布林带 ──
  upper_band: '布林上轨',
  middle_band: '布林中轨',
  lower_band: '布林下轨',

  // ── 支撑/阻力 ──
  support: '支撑位',
  resistance: '阻力位',
  support_level: '支撑位',
  resistance_level: '阻力位',
  next_support: '下一支撑位',
  next_resistance: '下一阻力位',

  // ── 24h 变化 ──
  change_24h: '24h 涨跌额',
  change_percent_24h: '24h 涨跌幅',
  high_24h: '24h 最高价',
  low_24h: '24h 最低价',

  // ── 更新时间 ──
  update_time: '更新时间',

  // ── 预测相关 ──
  predicted_trend: '预测趋势',
  prediction_days: '预测天数',
  predictions: '预测数据',
  confidence: '置信度',
  upper_bound: '预测上限',
  lower_bound: '预测下限',
  volatility: '波动率',
  risk_level: '风险等级',

  // ── 回测相关 ──
  initial_capital: '初始资金',
  final_capital: '最终权益',
  total_return: '总收益额',
  total_return_percent: '总收益率',
  total_trades: '交易次数',
  winning_trades: '盈利次数',
  losing_trades: '亏损次数',
  win_rate: '胜率',
  max_drawdown: '最大回撤额',
  max_drawdown_percent: '最大回撤率',
  sharpe_ratio: '夏普比率',
  buy_hold_return_percent: '买入持有收益率',
  strategy_beat_buy_hold: '策略跑赢持有',
  equity_curve: '权益曲线',
  trades: '交易记录',
  backtest_days: '回测天数',

  // ── 交易记录 ──
  entry_time: '入场时间',
  exit_time: '出场时间',
  action: '操作方向',
  pnl: '盈亏额',
  pnl_percent: '盈亏率',
  reason: '原因',

  // ── 预警相关 ──
  alerts: '预警列表',
  total_alerts: '预警总数',
  danger_count: '危险数量',
  warning_count: '警告数量',
  info_count: '提示数量',
  type: '预警类型',
  level: '严重级别',
  message: '预警消息',
  current_value: '当前值',
  threshold_value: '阈值',

  // ── 历史数据 ──
  ohlcv: 'K线数据',
  indicators: '技术指标',
  total_points: '数据点数',

  // ── 多时间框架预测 ──
  timeframe: '时间框架',
  prediction_periods: '预测期数',
  current_price: '当前价格',
  predicted_trend: '预测趋势',
  timeframes: '多时间框架预测',

  // ── 预测回测 ──
  initial_capital: '初始资金',
  final_capital: '最终权益',
  total_return_percent: '总收益率',
  total_trades: '交易次数',

  // ── API 参数 ──
  days: '回溯天数',
  history_days: '历史天数',
  initial_capital_param: '初始资金参数',
}

/** 时间框架标签 */
export const timeframeLabels: Record<string, string> = {
  '1h': '1小时',
  '4h': '4小时',
  '1d': '1天',
}

/** 市场周期阶段 → 中文 */
export const marketPhaseLabels: Record<string, string> = {
  bull_early: '牛市初期',
  bull_mid: '牛市中期',
  bull_late: '牛市末期',
  bear_early: '熊市初期',
  bear_mid: '熊市中期',
  bear_late: '熊市末期',
}

/** 趋势枚举 → 中文 */
export const trendLabels: Record<string, string> = {
  bullish: '看涨',
  bearish: '看跌',
  neutral: '震荡',
}

/** 风险等级 → 中文 */
export const riskLabels: Record<string, string> = {
  low: '低风险',
  medium: '中等风险',
  high: '高风险',
  extreme: '极高风险',
}

/** 预警级别 → 中文 */
export const alertLevelLabels: Record<string, string> = {
  critical: '严重',
  danger: '危险',
  warning: '警告',
  info: '提示',
}

/** 预警类型 → 中文 */
export const alertTypeLabels: Record<string, string> = {
  price: '价格',
  rsi: 'RSI',
  volatility: '波动率',
}

/** 交易动作 → 中文 */
export const actionLabels: Record<string, string> = {
  buy: '做多',
  sell: '做空',
}

/** 交易原因 → 中文（含动态百分比解析） */
export function tradeReasonLabel(reason: string): string {
  if (!reason) return reason

  // 账户级别
  if (reason === 'ACCT_TP_50' || reason === '+50%%TP') return '账户止盈 +50%'
  if (reason === 'ACCT_SL_20' || reason === '-20%%SL') return '账户止损 -20%'
  if (reason === 'EOP' || reason === 'EOP_L') return '期末平仓'
  if (reason === 'EOP_S') return '期末空单平仓'

  // 做多止盈/止损: L_TP8.8% 或 L_SL-8.8%
  const longTP = reason.match(/^L_TP([+-]?\d+\.?\d*)%$/)
  if (longTP) return `做多止盈 +${Math.abs(parseFloat(longTP[1]))}%`

  const longSL = reason.match(/^L_SL([+-]?\d+\.?\d*)%$/)
  if (longSL) return `做多止损 ${parseFloat(longSL[1]).toFixed(1)}%`

  // 做空止盈/止损: S_TP5.3% 或 S_SL4.0%
  const shortTP = reason.match(/^S_TP([+-]?\d+\.?\d*)%$/)
  if (shortTP) return `做空止盈 +${Math.abs(parseFloat(shortTP[1]))}%`

  const shortSL = reason.match(/^S_SL([+-]?\d+\.?\d*)%$/)
  if (shortSL) return `做空止损 ${Math.abs(parseFloat(shortSL[1])).toFixed(1)}%`

  // 旧格式兼容
  if (reason.startsWith('TP+')) return `止盈 ${reason.substring(3)}`
  if (reason.startsWith('SL') || reason.startsWith('止损')) return `止损 ${reason.replace(/^SL/, '').replace(/^止损/, '')}%`

  // 保底返回原文
  return reason
}

/** 获取字段中文名，找不到时返回原文 */
export function labelOf(key: string, fallback?: string): string {
  return fieldLabels[key] ?? fallback ?? key
}

/** 获取枚举值中文名 */
export function enumLabel(
  category: 'trend' | 'risk' | 'alertLevel' | 'alertType' | 'action',
  value: string,
): string {
  const maps: Record<string, Record<string, string>> = {
    trend: trendLabels,
    risk: riskLabels,
    alertLevel: alertLevelLabels,
    alertType: alertTypeLabels,
    action: actionLabels,
  }
  return maps[category]?.[value] ?? value
}

/** 给一个对象的所有字段标注中文名（用于调试/日志） */
export function annotate(obj: Record<string, any>): Record<string, { value: any; label: string }> {
  const result: Record<string, { value: any; label: string }> = {}
  for (const [key, value] of Object.entries(obj)) {
    result[key] = { value, label: labelOf(key) }
  }
  return result
}

/** 将对象字段名替换为中文展示名（用于导出/报表） */
export function toChineseKeys(obj: Record<string, any>): Record<string, any> {
  const result: Record<string, any> = {}
  for (const [key, value] of Object.entries(obj)) {
    result[labelOf(key)] = value
  }
  return result
}
