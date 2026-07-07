# BTC 测试系统

基于历史回测的比特币价格预测与预警系统。

## 功能

- **实时行情** — BTC/USD 实时价格与 24h 变化
- **技术指标** — SMA(7/25/99)、EMA(12/26)、RSI(14)、布林带、支撑/阻力位
- **价格预测** — 基于线性回归 + RSI 动量调整的 30 天价格预测，含置信区间
- **策略回测** — SMA 交叉 + RSI 确认的交易策略，180 天历史回测
- **市场预警** — 价格接近支撑/阻力、RSI 超买/超卖、波动率异常等多维度预警

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + TypeScript + Vite + ECharts |
| 后端 | Python 3.10+ / FastAPI |
| 数据 | CoinGecko API (免费) |
| 预测 | scikit-learn 线性回归 + 技术指标 |

## 快速启动

### 1. 启动后端

```bash
cd backend
pip install -r requirements.txt
python main.py
```

后端运行在 http://127.0.0.1:8000

### 2. 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端运行在 http://localhost:5173

### 3. 访问系统

打开浏览器访问 http://localhost:5173

## API 接口

| 路径 | 说明 |
|------|------|
| `GET /api/btc/price` | 当前 BTC 价格 |
| `GET /api/btc/history?days=180` | 历史 OHLCV + 指标数据 |
| `GET /api/predict?days=30` | 价格预测 |
| `GET /api/backtest?days=180` | 策略回测 |
| `GET /api/alerts` | 市场预警 |
| `GET /api/health` | 健康检查 |

## 预测方法

- **趋势估计**: 最近 60 日线性回归
- **动量调整**: RSI(14) 修正趋势斜率
- **置信区间**: 基于历史波动率，随时间平方根增长
- **趋势判定**: 回归斜率 + SMA-25 方向综合判断

## 回测策略

- **入场**: SMA-7 上穿 SMA-25 且 RSI < 70
- **出场**: SMA-7 下穿 SMA-25 或 RSI > 75
- 纯多头，全仓进出
- 与买入持有策略对比

## 离线模式

当 CoinGecko API 不可用时，系统自动使用随机游走模拟数据，确保前端界面始终可用。
