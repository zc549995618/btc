# BTC 价格预测模型文档

> 最后更新：2026-07-07
> 模型类型：线性回归 + RSI 动量调整 + 趋势衰减 + 均值回归
> 适用范围：1小时 / 4小时 / 1天 三个时间框架

---

## 1. 模型架构总览

```
原始数据 (Binance K线)
        │
        ▼
  技术指标计算 (SMA, EMA, RSI, 布林带, 支撑/阻力)
        │
        ▼
  ┌──────────────────────────────────────┐
  │        价格预测引擎                   │
  │                                      │
  │  1. 线性回归 → 趋势斜率              │
  │  2. RSI 调整 → 动量修正              │
  │  3. 趋势判定 → bullish/bearish/neutral │
  │  4. 趋势衰减 → 指数衰减              │
  │  5. 均值回归 → 向当前价靠拢          │
  │  6. 置信带   → 波动率区间            │
  └──────────────────────────────────────┘
        │
        ▼
  预测结果: {predicted_price, upper_bound, lower_bound, confidence}
```

---

## 2. 核心算法详解

### 2.1 数据准备

```python
# 回看窗口：最近 45 个周期
lookback = min(45, len(close))
recent_close = close[-lookback:]   # 取最近 45 个收盘价
X = np.arange(lookback)            # [0, 1, 2, ..., 44]
y = recent_close                   # 对应价格
```

**参数可调**：
| 参数 | 当前值 | 说明 | 调整效果 |
|------|-------|------|---------|
| `lookback` | 14 | 回归使用的历史数据量（近2周） | 增大→趋势更平滑 减小→反应更灵敏 |

### 2.2 线性回归求趋势

使用 scikit-learn 的 `LinearRegression` 拟合价格趋势：

```python
model = LinearRegression()
model.fit(X, y)
trend_slope = model.coef_[0]       # 每日/每周期变化量 (USD)
last_price = model.predict([[44]])  # 回归线最后一点的价格
```

**示例**：如果过去 45 天 BTC 从 $70,000 跌到 $61,000
```
trend_slope = (61000 - 70000) / 44 ≈ -204.5 USD/天
```

**趋势越陡，预测越偏向该方向**。

### 2.3 RSI 动量调整

用 RSI 修正趋势斜率，避免在极端位置盲目追涨杀跌：

```python
if current_rsi > 70:
    rsi_factor = 0.7      # 超买 → 降低上涨斜率（可能回调）
elif current_rsi < 30:
    rsi_factor = 1.3      # 超卖 → 增加反弹斜率（可能上涨）
else:
    rsi_factor = 1.0 + (50 - RSI) / 500   # 微调

adjusted_slope = trend_slope * rsi_factor
```

**RSI 因子效果表**：

| RSI 值 | 因子 | 效果 |
|--------|------|------|
| 80 (严重超买) | 0.70 | 上涨趋势降低 30% |
| 70 (超买) | 0.70 | 上涨趋势降低 30% |
| 50 (中性) | 1.00 | 不变 |
| 30 (超卖) | 1.30 | 下跌趋势加速 30% |
| 20 (严重超卖) | 1.30 | 下跌趋势加速 30% |

### 2.4 趋势方向判定

双重确认机制——回归趋势 + SMA-25 趋势：

```python
# 信号 1：线性回归方向
if adjusted_slope > 0:      reg_trend = "bullish"
elif adjusted_slope < 0:    reg_trend = "bearish"
else:                       reg_trend = "neutral"

# 信号 2：SMA-25 方向（最近 5 天的变化）
sma_recent = sma_25[-5:]
if sma_recent[-1] > sma_recent[0] * 1.01:   sma_trend = "bullish"
elif sma_recent[-1] < sma_recent[0] * 0.99: sma_trend = "bearish"
else:                                        sma_trend = "neutral"

# 综合判定
if reg_trend == sma_trend:      trend = reg_trend     # 双信号一致
elif reg_trend == "neutral":    trend = sma_trend     # 回归中性，跟均线
else:                           trend = "neutral"     # 信号冲突→震荡
```

| 回归方向 | SMA-25 方向 | 最终趋势 |
|---------|-------------|---------|
| ↑ 看涨 | ↑ 看涨 | **看涨** ✅ |
| ↓ 看跌 | ↓ 看跌 | **看跌** ✅ |
| ↑ 看涨 | ↓ 看跌 | **震荡** ⚠️ |
| ↓ 看跌 | ↑ 看涨 | **震荡** ⚠️ |
| — 中性 | ↑ 看涨 | **看涨** |
| — 中性 | ↓ 看跌 | **看跌** |

### 2.5 趋势衰减 + 均值回归

**这是防止预测价格无限发散的核心机制**。

```python
half_life = max(预测周期数 * 0.5, 5)

for i in range(预测周期数):
    days_forward = i + 1
    decay = math.exp(-days_forward / half_life)

    # 带衰减的趋势外推
    predicted = last_price + adjusted_slope * days_forward * decay

    # 均值回归：向当前价靠拢
    mean_reversion_weight = 1.0 - decay
    predicted = predicted * decay + current_price * mean_reversion_weight
```

**衰减效果**（以 30 天预测为例，half_life=15）：

| 第 N 天 | decay 值 | 趋势权重 | 均值回归权重 | 说明 |
|---------|---------|---------|------------|------|
| 1 | 0.935 | 93.5% | 6.5% | 几乎完全跟随趋势 |
| 5 | 0.716 | 71.6% | 28.4% | 趋势为主 |
| 10 | 0.513 | 51.3% | 48.7% | 趋势和回归各半 |
| 15 | 0.368 | 36.8% | 63.2% | 回归开始主导 |
| 30 | 0.135 | 13.5% | 86.5% | 几乎完全回归当前价 |

**公式可视化**：
```
decay = exp(-n / half_life)

第n天预测价 = last_price × decay + current_price × (1 - decay)
             ↑ 趋势部分          ↑ 均值回归部分
```

### 2.6 止损风险标记（Stop-Loss Risk）

每个预测点都会计算 **止损风险** 标记：

```python
stop_loss_risk = predicted_price < current_price * 0.95
```

当预测价格低于当前价格超过 5% 时，该标记为 `true`，表示存在止损风险。

**用途**：在预测图表上高亮显示需要止损的区间，帮助判断是否需要提前离场。

| `stop_loss_risk` | 含义 | 操作建议 |
|-----------------|------|---------|
| `false` | 预测价在 5% 范围内 | 正常持有 |
| `true` | 预测价跌破 5% 止损线 | 考虑止损或减仓 |

### 2.7 置信区间（置信带）

基于历史波动率计算置信区间，随时间推移动态增宽：

```python
# 基础不确定度 = 日波动率 × 当前价格
base_uncertainty = daily_vol * last_price

# 每个预测点的置信区间
uncertainty = base_uncertainty * sqrt(n) * z_score * horizon_factor

upper_bound = predicted_price + uncertainty
lower_bound = predicted_price - uncertainty
```

**参数说明**：

| 参数 | 当前值 | 含义 |
|------|-------|------|
| `daily_vol` | 动态计算 | 最近 N 天收益率标准差 |
| `sqrt(n)` | 动态 | 不确定性随时间平方根增长 |
| `z_score` | 1.96 (95%) | 置信度对应的 Z 值 |
| `horizon_factor` | 1.0 ~ 1.5 | 远期额外不确定性系数 |

**置信度对应的 Z 值**：

| 置信度 | Z 值 | 含义 |
|-------|------|------|
| 90% | 1.645 | 较窄区间，10%落在区间外 |
| 95% | 1.96 | **默认**，5%落在区间外 |
| 99% | 2.576 | 较宽区间，1%落在区间外 |

### 2.7 支撑/阻力位

从技术指标数据中提取：

```python
support = df["support"].iloc[-1]         # 支撑位
resistance = df["resistance"].iloc[-1]   # 阻力位
next_support = df["next_support"].iloc[-1]
next_resistance = df["next_resistance"].iloc[-1]
```

> 支撑/阻力计算方式见 `btc_service.py` 的 `compute_support_resistance()` 函数——通过对最近 90 个周期的局部极值点聚类计算。

---

## 3. 时间框架差异

| 维度 | 1小时 | 4小时 | 1天 |
|------|------|------|-----|
| 数据源 | Binance 1h K线 | Binance 4h K线 | Binance 1d K线 |
| 回看窗口 | 45 小时 | 45 个 4h 周期 | 45 天 |
| 预测数量 | 24 个（未来24h） | 24 个（未来4天） | 30 个（未来30天） |
| 时间步长 | 1 小时 | 4 小时 | 1 天 |
| 波动率 | 小时级 | 4小时级 | 日级 |

**典型差异**：
- **1小时**：短期波动大，趋势变化快，适合短线参考
- **4小时**：中期趋势，介于日线和小时线之间
- **1天**：长期趋势，受趋势衰减影响最大，均值回归效应最强

---

## 4. 如何修改预测策略

### 4.1 修改趋势敏感度

```python
# 在 predict_future_prices() 中找到：
lookback = min(45, len(close))   # ← 改这个数字

# 调大（如 60）：趋势更平滑，反应更慢
# 调小（如 20）：趋势更灵敏，容易过度反应
```

### 4.2 修改 RSI 调整力度

```python
# RSI 因子调整：
if current_rsi > 70:
    rsi_factor = 0.7    # ← 改这个数字（0.5=更强抑制，0.9=更弱抑制）
```

### 4.3 修改趋势衰减速度

```python
# 半衰期控制趋势衰减速度：
half_life = max(days_to_predict * 0.5, 5)   # ← 改 0.5

# 0.5 = 半衰期为预测周期的一半（当前）
# 0.2 = 更快衰减（预测更快回归均值）
# 1.0 = 更慢衰减（趋势持续更久）
```

### 4.4 修改置信区间宽度

```python
# 修改置信度：
confidence = 0.95   # ← 改这个值（0.90~0.99）

# 修改 horizon_factor 增长速度：
horizon_factor = 1.0 + (days_forward / days_to_predict) * 0.5   # ← 改 0.5
# 0 = 不额外增宽
# 1.0 = 增宽速度翻倍
```

### 4.5 完整参数速查表

| 参数 | 位置 | 当前值 | 说明 |
|------|------|-------|------|
| `lookback` | 第 52 行 / 第 237 行 | 14 | 回归回看周期数（近2周） |
| `rsi_factor` 阈值 | 第 75-80 行 | 70/30 | RSI 超买/超卖阈值 |
| `rsi_factor` 值 | 第 76/78 行 | 0.7/1.3 | RSI 调整强度 |
| `half_life` 系数 | 第 122/293 行 | 0.5 | 衰减半衰期 = 周期数 × 系数 |
| `confidence` | 函数参数 | 0.95 | 置信区间宽度 |
| `z_score` 映射 | 第 114/285 行 | 1.96 | 对应 95% 置信度 |
| `horizon_factor` 系数 | 第 141/303 行 | 0.5 | 远期不确定性额外增长率 |
| `days_to_predict` | 函数参数 | 30(日)/24(时) | 预测周期数 |

---

## 5. 调用流程

```mermaid
graph TD
    A[前端请求预测] --> B{哪个接口?}
    B -->|/api/predict| C[predict_future_prices]
    B -->|/api/predict/multi| D[get_multi_timeframe_predictions]
    
    D --> E1[1h: get_hourly_btc_data + predict_future_prices_timeframe]
    D --> E2[4h: get_timeframe_data'4h' + predict_future_prices_timeframe]
    D --> E3[1d: _load_data + predict_future_prices]
    
    C --> F[_load_data 获取日线数据]
    F --> G[predict_future_prices]
    G --> H[返回: 预测点 + 支撑/阻力 + 趋势]
```

### 接口说明

| 接口 | 参数 | 返回 |
|------|------|------|
| `GET /api/predict` | `days=30`, `history_days=180` | 单时间框架（日线）预测 |
| `GET /api/predict/multi` | 无参数 | 1h + 4h + 1d 三个时间框架 |

---

## 6. 与回测策略的关系

价格预测和回测策略是**两个独立的系统**：

| | 价格预测 | 回测策略 |
|------|---------|---------|
| 目的 | 预测未来价格走势 | 验证交易策略的历史表现 |
| 方法 | 线性回归 + 技术指标 | DCA 抄底 + 做空 + 风控 |
| 数据 | 最近 45 周期 | 最近 360 天 |
| 输出 | 价格区间 + 趋势方向 | 收益率 + 交易记录 |
| 修改位置 | `prediction_model.py` | `prediction_model.py` |

> ⚠️ 两个模型共用同一个文件但逻辑独立。修改回测策略不会影响预测模型，反之亦然。
