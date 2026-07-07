<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { fetchBacktest, fetchPredictionBacktest } from '../api'
import type { BacktestResponse, PredictionBacktestResponse } from '../types'
import { timeframeLabels, tradeReasonLabel } from '../types/display'

/**
 * 回测面板组件 Props
 * @property loading - 是否正在加载中
 */
const props = defineProps<{ loading: boolean }>()

const btData = ref<BacktestResponse | null>(null)
const btLoading = ref(true)
const btError = ref('')

const eqChartRef = ref<HTMLDivElement>()
let eqChart: echarts.ECharts | null = null
let eqResizeObserver: ResizeObserver | null = null

async function loadBacktest() {
  btLoading.value = true
  btError.value = ''
  try {
    btData.value = await fetchBacktest(360, 10000)
  } catch {
    btError.value = '回测数据获取失败'
  } finally {
    btLoading.value = false
  }
}

const winRateClass = computed(() => {
  if (!btData.value) return ''
  return btData.value.win_rate >= 50 ? 'value-up' : 'value-down'
})

const returnClass = computed(() => {
  if (!btData.value) return ''
  return btData.value.total_return_percent >= 0 ? 'value-up' : 'value-down'
})

const alphaText = computed(() => {
  if (!btData.value) return ''
  const diff = btData.value.total_return_percent - btData.value.buy_hold_return_percent
  return diff >= 0 ? `+${diff.toFixed(2)}%` : `${diff.toFixed(2)}%`
})

const alphaClass = computed(() => {
  if (!btData.value) return ''
  return btData.value.strategy_beat_buy_hold ? 'value-up' : 'value-down'
})

// Equity curve chart
const eqOption = computed(() => {
  if (!btData.value || !btData.value.equity_curve.length) return {}
  const ec = btData.value.equity_curve
  const labels = ec.map(e => {
    const d = new Date(e.timestamp)
    return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
  })
  const values = ec.map(e => e.price)

  return {
    backgroundColor: 'transparent',
    animation: false,
    grid: { left: 8, right: 8, top: 8, bottom: 8 },
    xAxis: {
      type: 'category',
      data: labels,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { show: false },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { show: false },
      axisLabel: { show: false },
      axisLine: { show: false },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(30, 34, 53, 0.95)',
      borderColor: '#2a2f45',
      textStyle: { color: '#e8eaed', fontSize: 11 },
      formatter: (params: any) => {
        const p = params[0]
        if (!p) return ''
        return `<div>${p.axisValue}</div><div style="font-weight:600">$${p.value.toLocaleString()}</div>`
      },
    },
    series: [
      {
        type: 'line',
        data: values,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: '#00c853' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 200, 83, 0.25)' },
            { offset: 1, color: 'rgba(0, 200, 83, 0.02)' },
          ]),
        },
        markLine: {
          silent: true,
          data: [
            {
              yAxis: btData.value.initial_capital,
              label: {
                formatter: `$${btData.value.initial_capital.toLocaleString()}`,
                color: '#5a6070',
                fontSize: 10,
                position: 'insideEndTop',
              },
              lineStyle: { color: '#5a6070', type: 'dashed', width: 1 },
            },
          ],
        },
      },
    ],
  }
})

function initEqChart() {
  if (!eqChartRef.value) return
  if (eqChart) {
    eqChart.dispose()
  }
  eqChart = echarts.init(eqChartRef.value, undefined, { renderer: 'canvas' })
  const opt = eqOption.value
  if (Object.keys(opt).length > 0) {
    eqChart.setOption(opt)
  }
  if (eqResizeObserver) eqResizeObserver.disconnect()
  eqResizeObserver = new ResizeObserver(() => eqChart?.resize())
  eqResizeObserver.observe(eqChartRef.value)
}

function formatTime(iso: string, mode: 'date' | 'datetime' = 'datetime'): string {
  const d = new Date(iso)
  if (mode === 'date') {
    return d.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' })
  }
  return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit' })
}

watch(eqOption, (opt) => {
  if (eqChart && Object.keys(opt).length > 0) {
    eqChart.setOption(opt, { notMerge: true })
  } else if (!eqChart && Object.keys(opt).length > 0) {
    nextTick(initEqChart)
  }
}, { deep: true })

watch(btData, (data) => {
  if (data) {
    nextTick(initEqChart)
  }
})

onMounted(() => {
  loadBacktest()
})

onUnmounted(() => {
  if (eqResizeObserver) eqResizeObserver.disconnect()
  if (eqChart) eqChart.dispose()
  if (predEqResizeObserver) predEqResizeObserver.disconnect()
  if (predEqChart) predEqChart.dispose()
})

// ── 基于预测价格的回测 ──

const predBtData = ref<PredictionBacktestResponse | null>(null)
const predBtLoading = ref(false)
const predBtError = ref('')
const predBtTimeframe = ref('1d')

const predEqChartRef = ref<HTMLDivElement>()
let predEqChart: echarts.ECharts | null = null
let predEqResizeObserver: ResizeObserver | null = null

async function loadPredictionBacktest() {
  predBtLoading.value = true
  predBtError.value = ''
  try {
    predBtData.value = await fetchPredictionBacktest(predBtTimeframe.value, 10000)
  } catch {
    predBtError.value = '预测回测数据获取失败'
  } finally {
    predBtLoading.value = false
  }
}

const predReturnClass = computed(() => {
  if (!predBtData.value) return ''
  return predBtData.value.total_return_percent >= 0 ? 'value-up' : 'value-down'
})

const predWinRateClass = computed(() => {
  if (!predBtData.value) return ''
  return predBtData.value.win_rate >= 50 ? 'value-up' : 'value-down'
})

// Prediction backtest equity curve chart option
const predEqOption = computed(() => {
  if (!predBtData.value || !predBtData.value.equity_curve.length) return {}
  const ec = predBtData.value.equity_curve
  const labels = ec.map((e, i) => {
    const d = new Date(e.timestamp)
    const opts: any = { month: 'short', day: 'numeric' }
    if (predBtTimeframe.value !== '1d') opts.hour = '2-digit'
    return d.toLocaleDateString('zh-CN', opts)
  })
  const values = ec.map(e => e.price)

  return {
    backgroundColor: 'transparent',
    animation: false,
    grid: { left: 5, right: 5, top: 8, bottom: 8 },
    xAxis: {
      type: 'category', data: labels,
      axisLine: { show: false }, axisTick: { show: false },
      axisLabel: { show: false }, splitLine: { show: false },
    },
    yAxis: {
      type: 'value', scale: true,
      splitLine: { show: false }, axisLabel: { show: false },
      axisLine: { show: false },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(30, 34, 53, 0.95)',
      borderColor: '#2a2f45',
      textStyle: { color: '#e8eaed', fontSize: 11 },
      formatter: (params: any) => {
        const p = params[0]
        if (!p) return ''
        return `<div>${p.axisValue}</div><div style="font-weight:600">$${p.value.toLocaleString()}</div>`
      },
    },
    series: [{
      type: 'line', data: values,
      smooth: true, symbol: 'none',
      lineStyle: { width: 2, color: '#448aff' },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(68, 138, 255, 0.25)' },
          { offset: 1, color: 'rgba(68, 138, 255, 0.02)' },
        ]),
      },
      markLine: {
        silent: true,
        data: [{
          yAxis: predBtData.value.initial_capital,
          label: {
            formatter: `$${predBtData.value.initial_capital.toLocaleString()}`,
            color: '#5a6070', fontSize: 10, position: 'insideEndTop',
          },
          lineStyle: { color: '#5a6070', type: 'dashed', width: 1 },
        }],
      },
    }],
  }
})

function initPredEqChart() {
  if (!predEqChartRef.value) return
  if (predEqChart) predEqChart.dispose()
  predEqChart = echarts.init(predEqChartRef.value, undefined, { renderer: 'canvas' })
  const opt = predEqOption.value
  if (Object.keys(opt).length > 0) predEqChart.setOption(opt)
  if (predEqResizeObserver) predEqResizeObserver.disconnect()
  predEqResizeObserver = new ResizeObserver(() => predEqChart?.resize())
  predEqResizeObserver.observe(predEqChartRef.value)
}

watch(predEqOption, (opt) => {
  if (predEqChart && Object.keys(opt).length > 0) {
    predEqChart.setOption(opt, { notMerge: true })
  } else if (!predEqChart && Object.keys(opt).length > 0) {
    nextTick(initPredEqChart)
  }
}, { deep: true })

watch(predBtData, (data) => {
  if (data) nextTick(initPredEqChart)
})
</script>

<template>
  <div class="card">
    <div class="card-header">
      <span class="card-title">策略回测 (360天)</span>
      <button class="refresh-btn" @click="loadBacktest" :disabled="btLoading">
        {{ btLoading ? '加载中...' : '刷新' }}
      </button>
    </div>

    <template v-if="btLoading && !btData">
      <div class="skeleton" style="height:40px;margin-bottom:12px" />
      <div class="skeleton" style="height:100px" />
    </template>

    <div v-else-if="btError" class="empty-state">
      <p>{{ btError }}</p>
    </div>

    <template v-else-if="btData">
      <div class="bt-metrics">
        <div class="metric primary-metric">
          <span class="metric-label">总收益率</span>
          <span class="metric-value" :class="returnClass">
            {{ btData.total_return_percent >= 0 ? '+' : '' }}{{ btData.total_return_percent.toFixed(2) }}%
          </span>
        </div>
        <div class="metric">
          <span class="metric-label">最终权益</span>
          <span class="metric-value">${{ btData.final_capital.toLocaleString() }}</span>
        </div>
        <div class="metric">
          <span class="metric-label">Alpha</span>
          <span class="metric-value" :class="alphaClass">{{ alphaText }}</span>
        </div>
      </div>

      <div class="bt-stats-grid">
        <div class="bt-stat">
          <span class="stat-label">交易次数</span>
          <span class="stat-value">{{ btData.total_trades }}</span>
        </div>
        <div class="bt-stat">
          <span class="stat-label">胜率</span>
          <span class="stat-value" :class="winRateClass">{{ btData.win_rate.toFixed(1) }}%</span>
        </div>
        <div class="bt-stat">
          <span class="stat-label">最大回撤</span>
          <span class="stat-value value-down">{{ btData.max_drawdown_percent.toFixed(2) }}%</span>
        </div>
        <div class="bt-stat">
          <span class="stat-label">夏普比率</span>
          <span class="stat-value" :class="btData.sharpe_ratio >= 1 ? 'value-up' : 'text-muted'">
            {{ btData.sharpe_ratio.toFixed(2) }}
          </span>
        </div>
        <div class="bt-stat">
          <span class="stat-label">持仓比</span>
          <span class="stat-value">
            {{ btData.total_trades > 0 ? ((btData.winning_trades / btData.total_trades) * 100).toFixed(1) : '0.0' }}%
          </span>
        </div>
        <div class="bt-stat">
          <span class="stat-label">买入持有</span>
          <span class="stat-value" :class="btData.buy_hold_return_percent >= 0 ? 'value-up' : 'value-down'">
            {{ btData.buy_hold_return_percent >= 0 ? '+' : '' }}{{ btData.buy_hold_return_percent.toFixed(2) }}%
          </span>
        </div>
      </div>

      <!-- Equity curve mini chart -->
      <div ref="eqChartRef" class="eq-chart" />

      <!-- 完整交易历史 -->
      <div v-if="btData.trades.length > 0" class="trades-section">
        <div class="trades-header">交易历史（共 {{ btData.trades.length }} 笔）</div>
        <div class="trades-table-wrap">
          <table class="trades-table">
            <thead>
              <tr>
                <th>入场时间</th>
                <th>出场时间</th>
                <th>方向</th>
                <th>入场价</th>
                <th>出场价</th>
                <th>盈亏</th>
                <th>收益率</th>
                <th>原因</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(t, i) in btData.trades" :key="i">
                <td class="td-nowrap">{{ formatTime(t.entry_time, 'date') }}</td>
                <td class="td-nowrap">{{ formatTime(t.exit_time, 'date') }}</td>
                <td>
                  <span class="badge-sm" :class="t.action === 'buy' ? 'badge-green' : 'badge-red'">
                    {{ t.action === 'buy' ? '做多' : '做空' }}
                  </span>
                </td>
                <td class="td-num">${{ t.entry_price.toLocaleString() }}</td>
                <td class="td-num">${{ t.exit_price.toLocaleString() }}</td>
                <td class="td-num" :class="t.pnl >= 0 ? 'value-up' : 'value-down'">
                  {{ t.pnl >= 0 ? '+' : '' }}${{ t.pnl.toLocaleString() }}
                </td>
                <td class="td-num" :class="t.pnl >= 0 ? 'value-up' : 'value-down'">
                  {{ t.pnl >= 0 ? '+' : '' }}{{ t.pnl_percent.toFixed(2) }}%
                </td>
                <td class="td-text text-muted">{{ tradeReasonLabel(t.reason) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- ── 预测价格回测 ── -->
      <div class="pred-bt-divider">
        <span class="pred-bt-divider-label">基于预测价格回测</span>
      </div>

      <div class="pred-bt-controls">
        <div class="timeframe-tabs">
          <button
            v-for="tf in ['1h', '4h', '1d']"
            :key="tf"
            :class="['tab-btn-sm', { active: predBtTimeframe === tf }]"
            @click="predBtTimeframe = tf"
          >
            {{ timeframeLabels[tf] || tf }}
          </button>
        </div>
        <button class="refresh-btn" @click="loadPredictionBacktest" :disabled="predBtLoading">
          {{ predBtLoading ? '运行中...' : '运行回测' }}
        </button>
      </div>

      <!-- 预测回测骨架 -->
      <div v-if="predBtLoading && !predBtData" class="pred-bt-skeleton">
        <div class="skeleton" style="height:40px;margin-bottom:8px" />
        <div class="skeleton" style="height:80px" />
      </div>

      <!-- 预测回测错误 -->
      <div v-else-if="predBtError" class="empty-state">
        <p>{{ predBtError }}</p>
      </div>

      <!-- 预测回测内容 -->
      <template v-else-if="predBtData">
        <div class="pred-bt-stats-grid">
          <div class="bt-stat">
            <span class="stat-label">总收益率 ({{ timeframeLabels[predBtTimeframe] || predBtTimeframe }})</span>
            <span class="stat-value" :class="predReturnClass">
              {{ predBtData.total_return_percent >= 0 ? '+' : '' }}{{ predBtData.total_return_percent.toFixed(2) }}%
            </span>
          </div>
          <div class="bt-stat">
            <span class="stat-label">交易次数</span>
            <span class="stat-value">{{ predBtData.total_trades }}</span>
          </div>
          <div class="bt-stat">
            <span class="stat-label">胜率</span>
            <span class="stat-value" :class="predWinRateClass">{{ predBtData.win_rate.toFixed(1) }}%</span>
          </div>
          <div class="bt-stat">
            <span class="stat-label">最大回撤</span>
            <span class="stat-value value-down">{{ predBtData.max_drawdown_percent.toFixed(2) }}%</span>
          </div>
          <div class="bt-stat">
            <span class="stat-label">夏普比率</span>
            <span class="stat-value" :class="predBtData.sharpe_ratio >= 1 ? 'value-up' : 'text-muted'">
              {{ predBtData.sharpe_ratio.toFixed(2) }}
            </span>
          </div>
          <div class="bt-stat">
            <span class="stat-label">最终权益</span>
            <span class="stat-value">${{ predBtData.final_capital.toLocaleString() }}</span>
          </div>
        </div>

        <!-- 预测权益曲线 -->
        <div ref="predEqChartRef" class="pred-eq-chart" />
      </template>
    </template>

    <div v-else class="empty-state">
      <p>暂无回测数据</p>
    </div>
  </div>
</template>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.refresh-btn {
  padding: 4px 12px;
  background: var(--bg-card-hover);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  color: var(--text-secondary);
  font-size: 0.8rem;
  cursor: pointer;
  transition: all 0.2s;
}
.refresh-btn:hover:not(:disabled) {
  background: var(--border-color);
  color: var(--text-primary);
}
.refresh-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.bt-metrics {
  display: flex;
  gap: 16px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.metric {
  flex: 1;
  min-width: 100px;
}
.metric-label {
  font-size: 0.72rem;
  color: var(--text-muted);
  display: block;
}
.metric-value {
  font-size: 1.2rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.bt-stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 10px;
  margin-bottom: 12px;
}
.bt-stat {
  background: var(--bg-secondary);
  border-radius: var(--radius-sm);
  padding: 8px 10px;
}
.bt-stat .stat-label {
  font-size: 0.7rem;
  color: var(--text-muted);
  display: block;
  margin-bottom: 2px;
}
.bt-stat .stat-value {
  font-size: 1rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.eq-chart {
  width: 100%;
  height: 100px;
  margin-bottom: 12px;
}

.trades-section {
  border-top: 1px solid var(--border-color);
  padding-top: 10px;
}
.trades-header {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  margin-bottom: 6px;
}
.trades-table-wrap {
  max-height: 260px;
  overflow-y: auto;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
}
.trades-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.72rem;
}
.trades-table thead {
  position: sticky;
  top: 0;
  z-index: 1;
}
.trades-table th {
  background: var(--bg-secondary);
  color: var(--text-muted);
  font-weight: 600;
  text-align: left;
  padding: 5px 6px;
  white-space: nowrap;
  border-bottom: 1px solid var(--border-color);
}
.trades-table td {
  padding: 4px 6px;
  border-bottom: 1px solid rgba(42, 47, 69, 0.3);
  vertical-align: middle;
}
.trades-table tbody tr:hover {
  background: rgba(68, 138, 255, 0.05);
}
.td-nowrap {
  white-space: nowrap;
}
.td-num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}
.td-text {
  max-width: 90px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.badge-sm {
  display: inline-block;
  font-size: 0.65rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 3px;
}
.badge-green {
  color: #00c853;
  background: rgba(0, 200, 83, 0.1);
}
.badge-red {
  color: #ff3b5c;
  background: rgba(255, 59, 92, 0.1);
}
.trades-scroll {
  max-height: 140px;
  overflow-y: auto;
}
.trade-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 4px 0;
  border-bottom: 1px solid rgba(42, 47, 69, 0.3);
}
.trade-info {
  display: flex;
  align-items: center;
  gap: 6px;
}
.trade-action {
  font-size: 0.7rem !important;
  padding: 1px 8px !important;
}
.trade-reason {
  color: var(--text-muted);
}
.trade-pnl {
  font-size: 0.85rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.empty-state {
  padding: 30px 0;
  text-align: center;
  color: var(--text-muted);
}

/* ── 预测回测区域 ── */
.pred-bt-divider {
  border-top: 1px solid var(--border-color);
  margin: 16px 0 12px;
  padding-top: 12px;
  display: flex;
  align-items: center;
}
.pred-bt-divider-label {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  background: var(--bg-card);
  padding-right: 10px;
}
.pred-bt-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.pred-bt-controls .timeframe-tabs {
  display: flex;
  gap: 3px;
  background: var(--bg-secondary);
  border-radius: 6px;
  padding: 2px;
}
.tab-btn-sm {
  padding: 3px 10px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--text-muted);
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.tab-btn-sm:hover {
  color: var(--text-primary);
  background: var(--bg-card-hover);
}
.tab-btn-sm.active {
  background: var(--bg-card);
  color: var(--text-primary);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
}
.pred-bt-stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 8px;
  margin-bottom: 10px;
}
.pred-eq-chart {
  width: 100%;
  height: 80px;
}
.pred-bt-skeleton {
  margin-bottom: 12px;
}
</style>
