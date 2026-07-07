<script setup lang="ts">
import { computed } from 'vue'
import type { BtcPriceResponse } from '../types'

/**
 * 价格头部组件 Props
 * @property priceData - 当前 BTC 价格数据（null 表示未获取到）
 * @property loading  - 是否正在加载中
 */
const props = defineProps<{
  priceData: BtcPriceResponse | null
  loading: boolean
}>()

const formattedPrice = computed(() => {
  if (!props.priceData) return '---'
  return '$' + props.priceData.price.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
})

const changePercent = computed(() => {
  if (!props.priceData) return null
  return props.priceData.change_percent_24h
})

const isUp = computed(() => {
  if (changePercent.value === null) return true
  return changePercent.value >= 0
})

const changeText = computed(() => {
  if (!props.priceData) return ''
  const sign = isUp.value ? '+' : ''
  return `${sign}$${props.priceData.change_24h.toFixed(2)} (${sign}${props.priceData.change_percent_24h.toFixed(2)}%)`
})
</script>

<template>
  <header class="header">
    <div class="header-inner">
      <div class="brand">
        <span class="brand-icon">₿</span>
        <div>
          <h1 class="brand-name">BTC 测试系统</h1>
          <span class="brand-sub">历史回测 · 趋势预测 · 智能预警</span>
        </div>
      </div>

      <div v-if="loading" class="price-skeleton">
        <div class="skeleton" style="width:160px;height:32px" />
        <div class="skeleton" style="width:120px;height:18px;margin-top:4px" />
      </div>

      <div v-else-if="priceData" class="price-display">
        <div class="price-row">
          <span class="price-value" :class="isUp ? 'value-up' : 'value-down'">
            {{ formattedPrice }}
          </span>
          <span class="change-badge" :class="isUp ? 'badge-green' : 'badge-red'">
            {{ isUp ? '▲' : '▼' }} {{ changeText }}
          </span>
        </div>
        <div class="price-meta">
          <span>24h高: ${{ priceData.high_24h.toLocaleString() }}</span>
          <span class="meta-sep">|</span>
          <span>24h低: ${{ priceData.low_24h.toLocaleString() }}</span>
        </div>
      </div>

      <div v-else class="price-display offline">
        <span class="price-value">--</span>
      </div>
    </div>
  </header>
</template>

<style scoped>
.header {
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-color);
  padding: 0 20px;
  position: sticky;
  top: 0;
  z-index: 100;
  backdrop-filter: blur(12px);
}
.header-inner {
  max-width: 1440px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
  gap: 20px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand-icon {
  font-size: 2rem;
  color: var(--accent-yellow);
}
.brand-name {
  font-size: 1.2rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.brand-sub {
  font-size: 0.75rem;
  color: var(--text-muted);
}
.price-display {
  text-align: right;
}
.price-row {
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: flex-end;
}
.price-value {
  font-size: 1.6rem;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}
.change-badge {
  font-size: 0.8rem;
}
.price-meta {
  font-size: 0.75rem;
  color: var(--text-muted);
  margin-top: 2px;
}
.meta-sep {
  margin: 0 6px;
}
.price-skeleton {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}
.offline .price-value {
  color: var(--text-muted);
}

@media (max-width: 640px) {
  .header-inner {
    flex-direction: column;
    align-items: flex-start;
  }
  .price-display {
    text-align: left;
    width: 100%;
  }
  .price-row {
    justify-content: flex-start;
  }
}
</style>
