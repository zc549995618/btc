<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { fetchMultiTimeframePrediction } from '../api'
import type { TimeframePrediction, MultiTimeframePredictionResponse } from '../types'
import { timeframeLabels } from '../types/display'

/**
 * 预测面板组件 Props
 * @property loading - 是否正在加载中
 */
const props = defineProps<{ loading: boolean }>()

const multiPredData = ref<MultiTimeframePredictionResponse | null>(null)
const predLoading = ref(true)
const predError = ref('')
const selectedTimeframe = ref('1d')

/** 根据选中的时间框架获取对应预测数据 */
const activePrediction = computed<TimeframePrediction | null>(() => {
  if (!multiPredData.value) return null
  return multiPredData.value.timeframes.find(tf => tf.timeframe === selectedTimeframe.value) ?? null
})

const miniChartRef = ref<HTMLDivElement>()
let miniChart: echarts.ECharts | null = null
let miniResizeObserver: ResizeObserver | null = null

async function loadPrediction() {
  predLoading.value = true
  predError.value = ''
  try {
    multiPredData.value = await fetchMultiTimeframePrediction()
  } catch {
    predError.value = '预测数据获取失败'
  } finally {
    predLoading.value = false
  }
}

function selectTimeframe(tf: string) {
  selectedTimeframe.value = tf
  nextTick(() => {
    if (multiPredData.value) {
      initMiniChart()
    }
  })
}

const trendIcon = computed(() => {
  const p = activePrediction.value
  if (!p) return '→'
  switch (p.predicted_trend) {
    case 'bullish': return '↑'
    case 'bearish': return '↓'
    default: return '→'
  }
})

const trendClass = computed(() => {
  const p = activePrediction.value
  if (!p) return ''
  switch (p.predicted_trend) {
    case 'bullish': return 'value-up'
    case 'bearish': return 'value-down'
    default: return 'text-muted'
  }
})

const trendText = computed(() => {
  const p = activePrediction.value
  if (!p) return ''
  switch (p.predicted_trend) {
    case 'bullish': return '看涨'
    case 'bearish': return '看跌'
    default: return '震荡'
  }
})

const riskBadgeClass = computed(() => {
  const p = activePrediction.value
  if (!p) return 'badge-blue'
  switch (p.risk_level) {
    case 'extreme': return 'badge-red'
    case 'high': return 'badge-red'
    case 'medium': return 'badge-yellow'
    default: return 'badge-green'
  }
})

const riskText = computed(() => {
  const p = activePrediction.value
  if (!p) return ''
  const map: Record<string, string> = {
    low: '低风险',
    medium: '中等风险',
    high: '高风险',
    extreme: '极高风险！',
  }
  return map[p.risk_level] || ''
})

// Mini prediction chart option
const miniOption = computed(() => {
  const ap = activePrediction.value
  if (!ap || !ap.predictions.length) return {}

  const preds = ap.predictions
  const labels = preds.map((p, i) => `D${i + 1}`)

  return {
    backgroundColor: 'transparent',
    animation: false,
    grid: { left: 5, right: 5, top: 8, bottom: 8 },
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
        const idx = params[0]?.dataIndex ?? 0
        const p = preds[idx]
        if (!p) return ''
        const date = new Date(p.timestamp).toLocaleDateString('zh-CN')
        return `<div>
          <div style="font-weight:600;margin-bottom:4px">${date}</div>
          <div>预测价格: <strong>$${p.predicted_price.toLocaleString()}</strong></div>
          <div>预测上限: $${p.upper_bound.toLocaleString()}</div>
          <div>预测下限: $${p.lower_bound.toLocaleString()}</div>
          <div>置信度: ${(p.confidence * 100).toFixed(0)}%</div>
        </div>`
      },
    },
    series: [
      {
        type: 'line',
        data: preds.map(p => p.predicted_price),
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: '#448aff' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(68, 138, 255, 0.3)' },
            { offset: 1, color: 'rgba(68, 138, 255, 0.02)' },
          ]),
        },
      },
      // Confidence band
      {
        type: 'line',
        data: preds.map(p => p.upper_bound),
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 0 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(68, 138, 255, 0.12)' },
            { offset: 1, color: 'rgba(68, 138, 255, 0.02)' },
          ]),
        },
      },
      {
        type: 'line',
        data: preds.map(p => p.lower_bound),
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 0 },
      },
    ],
  }
})

function initMiniChart() {
  if (!miniChartRef.value) return
  if (miniChart) {
    miniChart.dispose()
  }
  miniChart = echarts.init(miniChartRef.value, undefined, { renderer: 'canvas' })
  const opt = miniOption.value
  if (Object.keys(opt).length > 0) {
    miniChart.setOption(opt)
  }
  if (miniResizeObserver) miniResizeObserver.disconnect()
  miniResizeObserver = new ResizeObserver(() => miniChart?.resize())
  miniResizeObserver.observe(miniChartRef.value)
}

watch(miniOption, (opt) => {
  if (miniChart && Object.keys(opt).length > 0) {
    miniChart.setOption(opt, { notMerge: true })
  } else if (!miniChart && Object.keys(opt).length > 0) {
    nextTick(initMiniChart)
  }
}, { deep: true })

watch([multiPredData, selectedTimeframe], () => {
  if (multiPredData.value) {
    nextTick(initMiniChart)
  }
})

onMounted(() => {
  loadPrediction()
  // miniChartRef may not be in DOM yet (inside v-if); init when predData arrives
})

onUnmounted(() => {
  if (miniResizeObserver) miniResizeObserver.disconnect()
  if (miniChart) miniChart.dispose()
})
</script>

<template>
  <div class="card">
    <div class="card-header">
      <span class="card-title">价格预测</span>
      <button class="refresh-btn" @click="loadPrediction" :disabled="predLoading">
        {{ predLoading ? '加载中...' : '刷新' }}
      </button>
    </div>

    <!-- 时间框架选择 Tabs -->
    <div class="timeframe-tabs">
      <button
        v-for="tf in ['1h', '4h', '1d']"
        :key="tf"
        :class="['tab-btn', { active: selectedTimeframe === tf }]"
        @click="selectTimeframe(tf)"
      >
        {{ timeframeLabels[tf] || tf }}
      </button>
    </div>

    <!-- Skeleton -->
    <div v-if="predLoading && !multiPredData" class="pred-skeleton">
      <div class="skeleton" style="height:40px;margin-bottom:12px" />
      <div class="skeleton" style="height:140px" />
    </div>

    <!-- Error state -->
    <div v-else-if="predError" class="empty-state">
      <p>{{ predError }}</p>
    </div>

    <!-- Content -->
    <template v-else-if="activePrediction">
      <div class="pred-summary">
        <div class="pred-trend">
          <span class="trend-icon" :class="trendClass">{{ trendIcon }}</span>
          <div>
            <div class="trend-label">趋势预测 ({{ timeframeLabels[selectedTimeframe] || selectedTimeframe }})</div>
            <div class="trend-value" :class="trendClass">{{ trendText }}</div>
          </div>
        </div>
        <div class="pred-stats">
          <div class="stat">
            <span class="stat-label">支撑位</span>
            <span class="stat-value">${{ activePrediction.support_level.toLocaleString() }}</span>
          </div>
          <div class="stat">
            <span class="stat-label">阻力位</span>
            <span class="stat-value">${{ activePrediction.resistance_level.toLocaleString() }}</span>
          </div>
          <div class="stat">
            <span class="stat-label">波动率</span>
            <span class="stat-value">{{ (activePrediction.volatility * 100).toFixed(2) }}%</span>
          </div>
          <div class="stat">
            <span class="stat-label">风险等级</span>
            <span class="stat-value">
              <span class="badge" :class="riskBadgeClass">{{ riskText }}</span>
            </span>
          </div>
        </div>
      </div>

      <!-- Mini prediction chart -->
      <div ref="miniChartRef" class="mini-chart" />

      <!-- Prediction table (first 7 periods) -->
      <div class="pred-table-wrap">
        <table class="pred-table">
          <thead>
            <tr>
              <th>日期</th>
              <th>预测价格</th>
              <th>区间</th>
              <th>置信度</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(p, i) in activePrediction.predictions.slice(0, 7)" :key="i">
              <td class="text-muted text-sm">
                {{ new Date(p.timestamp).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: selectedTimeframe !== '1d' ? '2-digit' : undefined, minute: selectedTimeframe !== '1d' ? '2-digit' : undefined }) }}
              </td>
              <td class="font-bold">
                ${{ p.predicted_price.toLocaleString() }}
              </td>
              <td class="text-xs text-muted">
                ${{ p.lower_bound.toLocaleString(undefined, { maximumFractionDigits: 0 }) }} –
                ${{ p.upper_bound.toLocaleString(undefined, { maximumFractionDigits: 0 }) }}
              </td>
              <td>
                <div class="confidence-bar-wrap">
                  <div class="confidence-bar" :style="{ width: (p.confidence * 100) + '%' }" />
                </div>
                <span class="text-xs text-muted">{{ (p.confidence * 100).toFixed(0) }}%</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- No data -->
    <div v-else class="empty-state">
      <p>暂无预测数据</p>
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

/* 时间框架 Tab 选择器 */
.timeframe-tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 14px;
  background: var(--bg-secondary);
  border-radius: var(--radius-sm);
  padding: 3px;
  width: fit-content;
}
.tab-btn {
  padding: 5px 14px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.tab-btn:hover {
  color: var(--text-primary);
  background: var(--bg-card-hover);
}
.tab-btn.active {
  background: var(--bg-card);
  color: var(--text-primary);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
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

.pred-summary {
  display: flex;
  gap: 16px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.pred-trend {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 120px;
}
.trend-icon {
  font-size: 2rem;
  font-weight: 800;
}
.trend-label {
  font-size: 0.75rem;
  color: var(--text-muted);
}
.trend-value {
  font-size: 1.1rem;
  font-weight: 700;
}
.pred-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px 20px;
  flex: 1;
}
.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.stat-label {
  font-size: 0.72rem;
  color: var(--text-muted);
}
.stat-value {
  font-size: 0.9rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.mini-chart {
  width: 100%;
  height: 120px;
  margin-bottom: 14px;
}
.pred-table-wrap {
  overflow-x: auto;
}
.pred-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.82rem;
}
.pred-table th {
  text-align: left;
  padding: 4px 6px;
  color: var(--text-muted);
  font-weight: 500;
  border-bottom: 1px solid var(--border-color);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.pred-table td {
  padding: 6px;
  border-bottom: 1px solid rgba(42, 47, 69, 0.5);
}
.confidence-bar-wrap {
  width: 50px;
  height: 4px;
  background: var(--border-color);
  border-radius: 2px;
  overflow: hidden;
  display: inline-block;
  vertical-align: middle;
  margin-right: 4px;
}
.confidence-bar {
  height: 100%;
  background: var(--accent-blue);
  border-radius: 2px;
}
.empty-state {
  padding: 30px 0;
  text-align: center;
  color: var(--text-muted);
}
</style>
