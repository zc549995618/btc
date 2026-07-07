/**
 * BTC 测试系统 —— 后端 API 客户端
 * 所有函数参数均标注中文说明
 */

import axios from 'axios'
import type {
  AlertResponse,
  BacktestResponse,
  BtcPriceResponse,
  HistoryResponse,
  MultiTimeframePredictionResponse,
  PredictionBacktestResponse,
  PredictionResponse,
} from '../types'

const http = axios.create({
  baseURL: '/api',
  timeout: 20000,
})

/** 获取当前 BTC 价格 */
export async function fetchBtcPrice(): Promise<BtcPriceResponse> {
  const { data } = await http.get<BtcPriceResponse>('/btc/price')
  return data
}

/**
 * 获取历史 K线 + 技术指标数据
 * @param days 回溯天数（默认 180，对 1h/4h 自动换算为小时数）
 * @param timeframe 时间框架（'1h' / '4h' / '1d' / '1w'，默认 '1d'）
 */
export async function fetchHistory(
  days = 180,
  timeframe = '1d'
): Promise<HistoryResponse> {
  const { data } = await http.get<HistoryResponse>('/btc/history', {
    params: { days, timeframe },
  })
  return data
}

/**
 * 获取价格预测
 * @param days 预测天数（默认 30 天）
 * @param historyDays 回看历史天数（默认 180 天）
 */
export async function fetchPrediction(
  days = 30,
  historyDays = 180
): Promise<PredictionResponse> {
  const { data } = await http.get<PredictionResponse>('/predict', {
    params: { days, history_days: historyDays },
  })
  return data
}

/**
 * 运行策略回测
 * @param days 回测天数（默认 180 天）
 * @param initialCapital 初始资金 USD（默认 10000）
 */
export async function fetchBacktest(
  days = 180,
  initialCapital = 10000
): Promise<BacktestResponse> {
  const { data } = await http.get<BacktestResponse>('/backtest', {
    params: { days, initial_capital: initialCapital },
  })
  return data
}

/**
 * 获取多时间框架预测 (1h / 4h / 1d)
 */
export async function fetchMultiTimeframePrediction(): Promise<MultiTimeframePredictionResponse> {
  const { data } = await http.get<MultiTimeframePredictionResponse>('/predict/multi')
  return data
}

/**
 * 获取基于预测价格的回测
 * @param timeframe 时间框架（'1h' / '4h' / '1d'，默认 '1d'）
 * @param initialCapital 初始资金 USD（默认 10000）
 */
export async function fetchPredictionBacktest(
  timeframe = '1d',
  initialCapital = 10000
): Promise<PredictionBacktestResponse> {
  const { data } = await http.get<PredictionBacktestResponse>('/backtest/predict', {
    params: { timeframe, initial_capital: initialCapital },
  })
  return data
}

/** 获取市场预警 */
export async function fetchAlerts(): Promise<AlertResponse> {
  const { data } = await http.get<AlertResponse>('/alerts')
  return data
}

/** 健康检查 —— 检测后端是否在线 */
export async function healthCheck(): Promise<boolean> {
  try {
    await http.get('/health')
    return true
  } catch {
    return false
  }
}

/** 市场阶段类型 */
export interface MarketPhaseResponse {
  phase: string
  description: string
  current_price: number
  sma_50: number | null
  rsi_14: number
  price_vs_sma50: number | null
  update_time: string
}

/** 获取当前市场周期阶段 */
export async function fetchMarketPhase(): Promise<MarketPhaseResponse> {
  const { data } = await http.get<MarketPhaseResponse>('/btc/phase')
  return data
}
