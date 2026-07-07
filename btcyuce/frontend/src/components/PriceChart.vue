<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { fetchHistory, fetchMarketPhase } from '../api'
import type { MarketPhaseResponse, OHLCVPoint, IndicatorData, BtcPriceResponse, HistoryResponse } from '../types'
import { timeframeLabels, marketPhaseLabels } from '../types/display'

/**
 * 价格图表组件 Props
 * @property ohlcv      - K线数据列表（日线初始数据）
 * @property indicators - 技术指标数据列表（日线初始数据）
 * @property loading    - 是否正在加载中
 * @property priceData  - 当前 BTC 价格数据（null 表示未获取到）
 */
const props = defineProps<{
  ohlcv: OHLCVPoint[]
  indicators: IndicatorData[]
  loading: boolean
  priceData: BtcPriceResponse | null
}>()

const chartRef = ref<HTMLDivElement>()
let chartInstance: echarts.ECharts | null = null
let resizeObserver: ResizeObserver | null = null

// ── 时间框架状态 ──
const selectedTimeframe = ref('1d')
const chartSelfOhlcv = ref<OHLCVPoint[]>([])
const chartSelfIndicators = ref<IndicatorData[]>([])
const chartSelfLoading = ref(false)

// ── 市场周期阶段 ──
const marketPhase = ref<MarketPhaseResponse | null>(null)

async function loadMarketPhase() {
  try {
    marketPhase.value = await fetchMarketPhase()
  } catch {
    // ignore
  }
}

const phaseDisplay = computed(() => {
  if (!marketPhase.value) return ''
  const p = marketPhase.value.phase
  return (marketPhaseLabels as any)[p] || p
})

const phaseColor = computed(() => {
  if (!marketPhase.value) return ''
  const p = marketPhase.value.phase
  if (p.startsWith('bull')) return '#00c853'
  if (p.startsWith('bear')) return '#ff3b5c'
  return '#5a6070'
})

/** 根据时间框架选择数据源：1d 用 props，其他用自获取数据 */
const activeOhlcv = computed(() =>
  selectedTimeframe.value === '1d' ? props.ohlcv : chartSelfOhlcv.value
)
const activeIndicators = computed(() =>
  selectedTimeframe.value === '1d' ? props.indicators : chartSelfIndicators.value
)
const activeLoading = computed(() =>
  selectedTimeframe.value === '1d' ? props.loading : chartSelfLoading.value
)

/** 动态图表标题 */
const chartTitle = computed(() => {
  const tf = selectedTimeframe.value
  const label = timeframeLabels[tf] || '日线'
  return `BTC/USD 价格走势与技术指标 (${label})`
})

/** 时间框架对应的数据天数 */
function tfDays(timeframe: string): number {
  switch (timeframe) {
    case '1h': return 7
    case '4h': return 30
    case '1w': return 365
    default: return 180
  }
}

async function loadChartData(timeframe: string) {
  if (timeframe === '1d') return  // 1d 用 props 数据
  chartSelfLoading.value = true
  try {
    const data = await fetchHistory(tfDays(timeframe), timeframe)
    chartSelfOhlcv.value = data.ohlcv
    chartSelfIndicators.value = data.indicators
  } catch {
    console.warn(`获取 ${timeframe} 数据失败`)
    chartSelfOhlcv.value = []
    chartSelfIndicators.value = []
  } finally {
    chartSelfLoading.value = false
  }
}

function selectTimeframe(tf: string) {
  if (tf === selectedTimeframe.value) return
  selectedTimeframe.value = tf
  loadChartData(tf)
}

// Merge OHLCV and indicator data by timestamp
const mergedData = computed(() => {
  const ohlcv = activeOhlcv.value
  const indicators = activeIndicators.value
  const tsMap = new Map<string, { ohlcv: OHLCVPoint | null; ind: IndicatorData | null }>()
  for (const o of ohlcv) {
    tsMap.set(o.timestamp, { ohlcv: o, ind: null })
  }
  for (const i of indicators) {
    const existing = tsMap.get(i.timestamp)
    if (existing) existing.ind = i
    else tsMap.set(i.timestamp, { ohlcv: null, ind: i })
  }
  return Array.from(tsMap.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .filter(([_, v]) => v.ohlcv !== null)
})

// Build ECharts option
const chartOption = computed(() => {
  const data = mergedData.value
  if (data.length === 0) return {}

  const tf = selectedTimeframe.value
  const dateOpts: Intl.DateTimeFormatOptions =
    tf === '1h' || tf === '4h'
      ? { month: 'short', day: 'numeric', hour: '2-digit' }
      : { month: 'short', day: 'numeric' }
  const dates = data.map(([ts]) => {
    const d = new Date(ts)
    return d.toLocaleDateString('zh-CN', dateOpts)
  })

  // Candlestick data: [open, close, low, high]
  const candlestickData = data.map(([_, v]) => {
    const o = v.ohlcv!
    return [o.open, o.close, o.low, o.high]
  })

  // Volume
  const volumeData = data.map(([_, v]) => v.ohlcv!.volume)

  // SMA lines
  const sma7Data = data.map(([_, v]) => v.ind?.sma_7 ?? null)
  const sma25Data = data.map(([_, v]) => v.ind?.sma_25 ?? null)
  const sma99Data = data.map(([_, v]) => v.ind?.sma_99 ?? null)

  // Bollinger Bands
  const bbUpper = data.map(([_, v]) => v.ind?.upper_band ?? null)
  const bbMiddle = data.map(([_, v]) => v.ind?.middle_band ?? null)
  const bbLower = data.map(([_, v]) => v.ind?.lower_band ?? null)

  return {
    backgroundColor: 'transparent',
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(30, 34, 53, 0.95)',
      borderColor: '#2a2f45',
      textStyle: { color: '#e8eaed', fontSize: 12 },
      formatter: (params: any) => {
        let html = `<div style="font-weight:600;margin-bottom:4px">${params[0].axisValue}</div>`
        for (const p of params) {
          if (p.seriesName === '成交量') continue
          const val = typeof p.value === 'number'
            ? '$' + p.value.toLocaleString('en-US', { minimumFractionDigits: 2 })
            : Array.isArray(p.value)
              ? `O: ${p.value[0].toFixed(2)} / C: ${p.value[1].toFixed(2)} / L: ${p.value[2].toFixed(2)} / H: ${p.value[3].toFixed(2)}`
              : '--'
          html += `<div style="display:flex;justify-content:space-between;gap:16px">
            <span>${p.marker} ${p.seriesName}</span>
            <span style="font-weight:600;font-variant-numeric:tabular-nums">${val}</span>
          </div>`
        }
        return html
      },
    },
    grid: [
      { left: '3%', right: '3%', top: '8%', height: '68%' },
      { left: '3%', right: '3%', top: '82%', height: '14%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: dates,
        axisLine: { lineStyle: { color: '#2a2f45' } },
        axisLabel: {
          color: '#5a6070',
          fontSize: 10,
          rotate: 30,
          interval: Math.max(1, Math.floor(dates.length / 20)),
        },
        splitLine: { show: false },
        boundaryGap: true,
        gridIndex: 0,
      },
      {
        type: 'category',
        data: dates,
        axisLine: { show: false },
        axisLabel: { show: false },
        splitLine: { show: false },
        gridIndex: 1,
        boundaryGap: true,
      },
    ],
    yAxis: [
      {
        type: 'value',
        scale: true,
        splitLine: { lineStyle: { color: '#1a1d2e', type: 'dashed' } },
        axisLabel: {
          color: '#5a6070',
          fontSize: 10,
          formatter: (v: number) => '$' + (v / 1000).toFixed(v > 10000 ? 0 : 1) + 'k',
        },
        gridIndex: 0,
      },
      {
        type: 'value',
        splitLine: { show: false },
        axisLabel: { show: false },
        gridIndex: 1,
      },
    ],
    series: [
      // 成交量
      {
        name: '成交量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: volumeData.map((v, i) => {
          const ohlcvItem = data[i][1].ohlcv!
          const color = ohlcvItem.close >= ohlcvItem.open ? '#00c853' : '#ff3b5c'
          return { value: v, itemStyle: { color } }
        }),
        barWidth: '60%',
      },
      // K线
      {
        name: 'BTC/USD (K线)',
        type: 'candlestick',
        data: candlestickData,
        itemStyle: {
          color: '#00c853',
          color0: '#ff3b5c',
          borderColor: '#00c853',
          borderColor0: '#ff3b5c',
        },
      },
      // 简单移动均线 SMA-7
      {
        name: 'SMA-7 (简单移动均线)',
        type: 'line',
        data: sma7Data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: '#448aff' },
        connectNulls: false,
      },
      // 简单移动均线 SMA-25
      {
        name: 'SMA-25 (简单移动均线)',
        type: 'line',
        data: sma25Data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: '#ff9100' },
        connectNulls: false,
      },
      // 简单移动均线 SMA-99
      {
        name: 'SMA-99 (简单移动均线)',
        type: 'line',
        data: sma99Data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: '#7c4dff', type: 'dashed' },
        connectNulls: false,
      },
      // 布林带上轨
      {
        name: '布林带上轨',
        type: 'line',
        data: bbUpper,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: '#5a6070', type: 'dotted' },
        connectNulls: false,
      },
      // 布林带中轨
      {
        name: '布林带中轨',
        type: 'line',
        data: bbMiddle,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: '#5a6070', type: 'dotted' },
        connectNulls: false,
      },
      // 布林带下轨
      {
        name: '布林带下轨',
        type: 'line',
        data: bbLower,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1, color: '#5a6070', type: 'dotted' },
        connectNulls: false,
      },
    ],
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        start: Math.max(0, 100 - 90),
        end: 100,
      },
      {
        type: 'slider',
        xAxisIndex: [0, 1],
        start: Math.max(0, 100 - 90),
        end: 100,
        height: 12,
        bottom: 2,
        borderColor: '#2a2f45',
        backgroundColor: '#1a1d2e',
        fillerColor: 'rgba(68, 138, 255, 0.15)',
        handleStyle: { color: '#448aff' },
        textStyle: { color: '#5a6070' },
      },
    ],
  }
})

/**
 * Initialize or re-initialize the ECharts instance.
 * Called once the chart container is guaranteed in the DOM.
 */
function initChart() {
  if (!chartRef.value) return
  // Clean up previous instance if re-initializing
  if (chartInstance) {
    chartInstance.dispose()
  }
  chartInstance = echarts.init(chartRef.value, undefined, { renderer: 'canvas' })
  const opt = chartOption.value
  if (Object.keys(opt).length > 0) {
    chartInstance.setOption(opt)
  }

  // Resize observer
  if (resizeObserver) resizeObserver.disconnect()
  resizeObserver = new ResizeObserver(() => {
    chartInstance?.resize()
  })
  resizeObserver.observe(chartRef.value)
}

/** Watch data → re-render chart */
watch(chartOption, (opt) => {
  if (chartInstance && Object.keys(opt).length > 0) {
    chartInstance.setOption(opt)
  } else if (!chartInstance && Object.keys(opt).length > 0) {
    // Re-init if instance was lost (e.g. after v-show toggle)
    nextTick(initChart)
  }
}, { deep: true })

/** Watch loading → when loading finishes, (re)initialize chart */
watch(() => activeLoading.value, (isLoading) => {
  if (!isLoading && mergedData.value.length > 0) {
    nextTick(initChart)
  }
})

/** Watch data source change (timeframe switch) */
watch(mergedData, (data) => {
  if (data.length > 0 && !activeLoading.value) {
    nextTick(initChart)
  }
}, { deep: true })

onMounted(() => {
  if (!props.loading) {
    nextTick(initChart)
  }
  loadMarketPhase()
})

onUnmounted(() => {
  if (resizeObserver) resizeObserver.disconnect()
  if (chartInstance) chartInstance.dispose()
})
</script>

<template>
  <div class="card chart-card">
    <div class="card-header">
      <div class="header-title-row">
        <span class="card-title">{{ chartTitle }}</span>
        <span
          v-if="marketPhase"
          class="phase-badge"
          :style="{ background: phaseColor + '22', color: phaseColor, borderColor: phaseColor }"
        >
          {{ phaseDisplay }}
        </span>
        <!-- 时间框架 Tab -->
        <div class="timeframe-tabs">
          <button
            v-for="tf in ['1h', '4h', '1d', '1w']"
            :key="tf"
            :class="['tab-btn', { active: selectedTimeframe === tf }]"
            @click="selectTimeframe(tf)"
          >
            {{ timeframeLabels[tf] || tf }}
          </button>
        </div>
      </div>
      <div v-if="!activeLoading && priceData" class="chart-legend-hint">
        <span class="legend-dot" style="background:#448aff" /> SMA-7
        <span class="legend-dot" style="background:#ff9100;margin-left:10px" /> SMA-25
        <span class="legend-dot" style="background:#7c4dff;margin-left:10px" /> SMA-99
      </div>
    </div>
    <!-- Skeleton -->
    <div
      v-show="activeLoading"
      class="skeleton chart-skeleton"
    />
    <!-- Chart container -->
    <div
      v-show="!activeLoading"
      ref="chartRef"
      class="chart-container"
    />
  </div>
</template>

<style scoped>
.chart-card {
  padding: 16px;
}
.card-header {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  margin-bottom: 8px;
  gap: 8px;
}
.header-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
/* 市场周期阶段标记 */
.phase-badge {
  display: inline-block;
  font-size: 0.68rem;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 10px;
  border: 1px solid;
  letter-spacing: 0.02em;
  white-space: nowrap;
}
/* 时间框架 Tab */
.timeframe-tabs {
  display: flex;
  gap: 3px;
  background: var(--bg-secondary);
  border-radius: 6px;
  padding: 2px;
}
.tab-btn {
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
.tab-btn:hover {
  color: var(--text-primary);
  background: var(--bg-card-hover);
}
.tab-btn.active {
  background: var(--bg-card);
  color: var(--text-primary);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
}
.chart-container {
  width: 100%;
  height: 420px;
}
.chart-skeleton {
  width: 100%;
  height: 420px;
}
.legend-dot {
  display: inline-block;
  width: 10px;
  height: 3px;
  border-radius: 2px;
  vertical-align: middle;
  margin-right: 4px;
}
.chart-legend-hint {
  font-size: 0.75rem;
  color: var(--text-muted);
}
</style>
