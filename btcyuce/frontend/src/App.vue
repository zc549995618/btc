<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PriceHeader from './components/PriceHeader.vue'
import PriceChart from './components/PriceChart.vue'
import PredictionPanel from './components/PredictionPanel.vue'
import BacktestPanel from './components/BacktestPanel.vue'
import AlertPanel from './components/AlertPanel.vue'
import { fetchBtcPrice, fetchHistory } from './api'
import type { BtcPriceResponse, OHLCVPoint, IndicatorData } from './types'

const priceData = ref<BtcPriceResponse | null>(null)
const ohlcv = ref<OHLCVPoint[]>([])
const indicators = ref<IndicatorData[]>([])
const loading = ref(true)
const error = ref('')

async function loadInitialData() {
  loading.value = true
  error.value = ''
  try {
    const [price, hist] = await Promise.all([
      fetchBtcPrice(),
      fetchHistory(180),
    ])
    priceData.value = price
    ohlcv.value = hist.ohlcv
    indicators.value = hist.indicators
  } catch (e: any) {
    console.error('Failed to load data:', e)
    error.value = '无法连接后端服务，请确保 Python 后端已启动 (python main.py)'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadInitialData()
})
</script>

<template>
  <div class="app-container">
    <!-- Header -->
    <PriceHeader
      :price-data="priceData"
      :loading="loading"
    />

    <!-- Error banner -->
    <div v-if="error" class="error-banner">
      <span class="error-icon">⚠</span>
      {{ error }}
      <button class="retry-btn" @click="loadInitialData">重试</button>
    </div>

    <!-- Main content -->
    <main class="main-content">
      <div class="grid-layout">
        <!-- Chart – full width -->
        <section class="chart-section">
          <PriceChart
            :ohlcv="ohlcv"
            :indicators="indicators"
            :loading="loading"
            :price-data="priceData"
          />
        </section>

        <!-- Two-column below chart -->
        <div class="bottom-grid">
          <PredictionPanel :loading="loading" />
          <BacktestPanel :loading="loading" />
        </div>

        <!-- Alerts row -->
        <section class="alerts-section">
          <AlertPanel :loading="loading" />
        </section>
      </div>
    </main>
  </div>
</template>

<style scoped>
.app-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.error-banner {
  margin: 8px 16px 0;
  padding: 12px 16px;
  background: rgba(255, 59, 92, 0.12);
  border: 1px solid rgba(255, 59, 92, 0.3);
  border-radius: var(--radius-sm);
  color: var(--accent-red);
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 0.9rem;
}
.error-icon {
  font-size: 1.2rem;
}
.retry-btn {
  margin-left: auto;
  padding: 4px 14px;
  background: rgba(255, 59, 92, 0.2);
  border: 1px solid rgba(255, 59, 92, 0.4);
  border-radius: 6px;
  color: var(--accent-red);
  cursor: pointer;
  font-size: 0.85rem;
  transition: background 0.2s;
}
.retry-btn:hover {
  background: rgba(255, 59, 92, 0.3);
}

.main-content {
  flex: 1;
  padding: 16px;
  max-width: 1440px;
  width: 100%;
  margin: 0 auto;
}

.grid-layout {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.chart-section {
  min-height: 450px;
}

.bottom-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

@media (max-width: 900px) {
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}

.alerts-section {
  min-height: 120px;
}
</style>
