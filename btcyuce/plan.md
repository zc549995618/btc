# BTC/USD 价格走势图多时间框架切换 实施计划

## 需求
BTC/USD 价格走势图支持切换 **1小时 / 4小时 / 1天 / 1周** 四个时间维度的 K 线展示。

## 现状分析

### 当前数据流
- `App.vue` → `fetchHistory(180)` → `ohlcv` / `indicators` props → `PriceChart.vue`
- 后端 `/api/btc/history?days=180` 只返回日级 OHLCV + 技术指标
- 已有基础设施：`get_hourly_btc_data()` 和 `aggregate_to_timeframe()`（上一轮新增）

### 需要改动的地方
| 文件 | 改动 |
|------|------|
| `backend/main.py` | `/api/btc/history` 增加 `timeframe` 参数 |
| `frontend/src/api/index.ts` | 修改 `fetchHistory()` 支持 timeframe |
| `frontend/src/components/PriceChart.vue` | 增加时间框架 Tab + 数据自管理 |

---

## 实施步骤

### Step 1: 后端 — /api/btc/history 增加 timeframe 参数

修改 `main.py` 的 `get_btc_history` 端点，增加 `timeframe: str = '1d'` 参数：

```python
@app.get("/api/btc/history", response_model=HistoryResponse)
async def get_btc_history(days: int = 180, timeframe: str = '1d'):
    """Historical OHLCV and indicator data for a given timeframe."""
```

逻辑分支：
- `timeframe='1h'`：调用 `get_hourly_btc_data(168)`（7天），返回小时级数据
- `timeframe='4h'`：获取小时级数据(30天)，聚合为 4h，计算指标
- `timeframe='1d'`：现有逻辑不变
- `timeframe='1w'`：用现有日级数据(365天)聚合成周 OHLCV，计算指标

新增 `aggregate_to_weekly(df: pd.DataFrame) -> pd.DataFrame` 在 `btc_service.py` 中：
- 按周分组（ISO week number），取周一开盘、周末收盘、周最高、周最低、周总成交量

**复用**：`compute_all_indicators()` 对于所有时间框架都适用，因为指标计算不依赖数据频率。

### Step 2: 前端 — api/index.ts 修改 fetchHistory

```typescript
/**
 * 获取历史 K线 + 技术指标数据
 * @param days 回溯天数（默认 180）
 * @param timeframe 时间框架（1h/4h/1d/1w，默认 1d）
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
```

### Step 3: 前端 — PriceChart.vue 重构

**关键改动：**

1. **新增状态变量：**
   - `selectedTimeframe` ref（默认 `'1d'`）
   - `chartOhlcv` / `chartIndicators` ref（代替 props 数据）
   - `chartLoading` ref
   - `chartError` ref

2. **新增 `loadChartData()`：**
   - 调用 `fetchHistory()` 并传入 `selectedTimeframe`
   - 计算对应天数：1h=7天, 4h=30天, 1d=180天, 1w=365天

3. **时间框架 Tab UI：**
   - 在 `card-header` 标题旁添加 4 个 Tab 按钮
   - 复用 PredictionPanel 的 `.timeframe-tabs` 样式模式

4. **数据合并逻辑更新：**
   - 现有 `mergedData` computed 改为使用 `chartOhlcv` / `chartIndicators`
   - 当 `selectedTimeframe === '1d'` 时，优先使用 props（兼容父组件初始加载）
   - 其他时间框架使用自管理数据

5. **图表标题动态化：**
   - 根据 `selectedTimeframe` 动态设置标题
   - "BTC/USD 价格走势与技术指标 (1小时/4小时/1天/1周)"

6. **X 轴标签格式化：**
   - 1h/4h：显示 `hour: '2-digit'` 时间
   - 1d：现有格式不变
   - 1w：显示 `month: 'short', day: 'numeric'`

### Step 4: 验证

1. 启动后端：`cd backend && python main.py`
2. 启动前端：`cd frontend && npm run dev`
3. 验证清单：
   - [x] 图表上方出现 1小时 / 4小时 / 1天 / 1周 四个 Tab
   - [x] 默认选中"1天"，图表正常渲染
   - [x] 切换到"1小时"，加载小时级 K 线
   - [x] 切换到"4小时"，加载 4h K 线
   - [x] 切换到"1周"，加载周 K 线
   - [x] 切换时图表正确更新，无闪烁/报错
   - [x] 离线模式（fallback data）也正常工作
   - [x] 成交量、SMA、布林带等指标随数据频率自动适配
