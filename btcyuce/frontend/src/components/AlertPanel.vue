<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { fetchAlerts } from '../api'
import type { AlertResponse, AlertLevel } from '../types'

/**
 * 预警面板组件 Props
 * @property loading - 是否正在加载中
 */
const props = defineProps<{ loading: boolean }>()

const alertData = ref<AlertResponse | null>(null)
const alertLoading = ref(true)
const alertError = ref('')

async function loadAlerts() {
  alertLoading.value = true
  alertError.value = ''
  try {
    alertData.value = await fetchAlerts()
  } catch {
    alertError.value = '预警数据获取失败'
  } finally {
    alertLoading.value = false
  }
}

const prioritizedAlerts = computed(() => {
  if (!alertData.value) return []
  const order: Record<string, number> = { critical: 0, danger: 1, warning: 2, info: 3 }
  return [...alertData.value.alerts].sort(
    (a, b) => (order[a.level] ?? 9) - (order[b.level] ?? 9)
  )
})

const severityCount = computed(() => {
  if (!alertData.value) return { critical: 0, danger: 0, warning: 0, info: 0 }
  return {
    critical: alertData.value.alerts.filter(a => a.level === 'critical').length,
    danger: alertData.value.alerts.filter(a => a.level === 'danger').length,
    warning: alertData.value.alerts.filter(a => a.level === 'warning').length,
    info: alertData.value.alerts.filter(a => a.level === 'info').length,
  }
})

function levelIcon(level: string): string {
  switch (level) {
    case 'critical': return '🔴'
    case 'danger': return '🟠'
    case 'warning': return '🟡'
    case 'info': return '🔵'
    default: return '⚪'
  }
}

function typeLabel(type: string): string {
  switch (type) {
    case 'price': return '价格'
    case 'rsi': return 'RSI'
    case 'volatility': return '波动率'
    default: return type
  }
}

onMounted(() => {
  loadAlerts()
})
</script>

<template>
  <div class="card">
    <div class="card-header">
      <div class="header-left">
        <span class="card-title">市场预警</span>
        <div v-if="alertData" class="alert-counts">
          <span v-if="severityCount.critical > 0" class="count-badge count-critical">
            {{ severityCount.critical }} 严重
          </span>
          <span v-if="severityCount.danger > 0" class="count-badge count-danger">
            {{ severityCount.danger }} 危险
          </span>
          <span v-if="severityCount.warning > 0" class="count-badge count-warning">
            {{ severityCount.warning }} 警告
          </span>
          <span v-if="alertData.total_alerts === 0" class="count-badge count-safe">
            无预警
          </span>
        </div>
      </div>
      <button class="refresh-btn" @click="loadAlerts" :disabled="alertLoading">
        {{ alertLoading ? '加载中...' : '刷新' }}
      </button>
    </div>

    <template v-if="alertLoading && !alertData">
      <div class="skeleton" style="height:60px" />
    </template>

    <div v-else-if="alertError" class="empty-state">
      <p>{{ alertError }}</p>
    </div>

    <div v-else-if="alertData && alertData.alerts.length === 0" class="empty-state">
      <span style="font-size:2rem">✅</span>
      <p style="margin-top:6px;color:var(--accent-green);font-weight:600">当前无预警信号</p>
      <p class="text-xs text-muted">市场状态正常</p>
    </div>

    <div v-else-if="alertData" class="alert-list">
      <div
        v-for="(alert, i) in prioritizedAlerts"
        :key="i"
        class="alert-item"
        :class="`alert-${alert.level}`"
      >
        <div class="alert-icon-col">
          <span class="alert-level-icon">{{ levelIcon(alert.level) }}</span>
        </div>
        <div class="alert-body">
          <div class="alert-header-row">
            <span class="alert-type">{{ typeLabel(alert.type) }}</span>
            <span class="alert-level-badge" :class="`badge-${alert.level === 'critical' ? 'red' : alert.level === 'danger' ? 'red' : alert.level === 'warning' ? 'yellow' : 'blue'}`">
              {{ alert.level === 'critical' ? '严重' : alert.level === 'danger' ? '危险' : alert.level === 'warning' ? '警告' : '提示' }}
            </span>
          </div>
          <p class="alert-message">{{ alert.message }}</p>
          <div class="alert-meta text-xs text-muted">
            <span>当前: {{ alert.type === 'rsi' ? alert.current_value.toFixed(1) : alert.type === 'volatility' ? alert.current_value.toFixed(1) + '%' : '$' + alert.current_value.toLocaleString() }}</span>
            <span class="meta-sep">|</span>
            <span>阈值: {{ alert.type === 'rsi' ? alert.threshold_value.toFixed(1) : alert.type === 'volatility' ? alert.threshold_value.toFixed(1) + '%' : '$' + alert.threshold_value.toLocaleString() }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="empty-state">
      <p>暂无预警数据</p>
    </div>
  </div>
</template>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
  flex-wrap: wrap;
  gap: 8px;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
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

.alert-counts {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.count-badge {
  font-size: 0.72rem;
  padding: 2px 8px;
  border-radius: 10px;
  font-weight: 600;
}
.count-critical {
  background: rgba(255, 59, 92, 0.25);
  color: #ff3b5c;
}
.count-danger {
  background: rgba(255, 145, 0, 0.2);
  color: #ff9100;
}
.count-warning {
  background: rgba(255, 193, 7, 0.2);
  color: #ffc107;
}
.count-safe {
  background: rgba(0, 200, 83, 0.15);
  color: #00c853;
}

.alert-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.alert-item {
  display: flex;
  gap: 10px;
  padding: 10px 12px;
  background: var(--bg-secondary);
  border-radius: var(--radius-sm);
  border-left: 3px solid transparent;
  transition: background 0.2s;
}
.alert-item:hover {
  background: var(--bg-card-hover);
}
.alert-critical,
.alert-danger {
  border-left-color: #ff3b5c;
}
.alert-warning {
  border-left-color: #ffc107;
}
.alert-info {
  border-left-color: #448aff;
}

.alert-icon-col {
  flex-shrink: 0;
  padding-top: 2px;
}
.alert-level-icon {
  font-size: 1.1rem;
}

.alert-body {
  flex: 1;
  min-width: 0;
}
.alert-header-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.alert-type {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-primary);
}
.alert-level-badge {
  font-size: 0.65rem !important;
  padding: 1px 8px !important;
}
.alert-message {
  font-size: 0.85rem;
  color: var(--text-secondary);
  line-height: 1.4;
}
.alert-meta {
  margin-top: 3px;
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.meta-sep {
  color: var(--border-color);
}

.empty-state {
  padding: 30px 0;
  text-align: center;
  color: var(--text-muted);
}
</style>
