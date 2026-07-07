"""
BTC 测试系统 —— API 接口自动化测试工具

测试所有接口是否返回 200 OK，不会报 404 或 500。
同时校验响应数据的结构完整性。

用法：
    # 后端已启动（默认 http://127.0.0.1:8000）
    python test_api.py

    # 指定后端地址
    python test_api.py --base-url http://localhost:8000

    # 输出 JSON 格式报告
    python test_api.py --json
"""

import argparse
import json
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx


# ---------------------------------------------------------------------------
# 测试用例定义
# ---------------------------------------------------------------------------

TestResult = Dict[str, Any]

_base_url = "http://127.0.0.1:8000"

ENDPOINTS = [
    # (name, method, url, params, expected_fields)
    {
        "name": "健康检查",
        "method": "GET",
        "path": "/api/health",
        "params": {},
        "expected_fields": ["status"],
    },
    {
        "name": "当前价格",
        "method": "GET",
        "path": "/api/btc/price",
        "params": {},
        "expected_fields": ["price", "change_24h", "change_percent_24h", "high_24h", "low_24h", "update_time"],
    },
    {
        "name": "历史数据",
        "method": "GET",
        "path": "/api/btc/history",
        "params": {"days": 30},
        "expected_fields": ["ohlcv", "indicators", "total_points"],
    },
    {
        "name": "历史数据(默认参数)",
        "method": "GET",
        "path": "/api/btc/history",
        "params": {},
        "expected_fields": ["ohlcv", "indicators", "total_points"],
    },
    {
        "name": "历史数据(1小时)",
        "method": "GET",
        "path": "/api/btc/history",
        "params": {"days": 7, "timeframe": "1h"},
        "expected_fields": ["ohlcv", "indicators", "total_points"],
    },
    {
        "name": "历史数据(4小时)",
        "method": "GET",
        "path": "/api/btc/history",
        "params": {"days": 30, "timeframe": "4h"},
        "expected_fields": ["ohlcv", "indicators", "total_points"],
    },
    {
        "name": "历史数据(1周)",
        "method": "GET",
        "path": "/api/btc/history",
        "params": {"days": 365, "timeframe": "1w"},
        "expected_fields": ["ohlcv", "indicators", "total_points"],
    },
    {
        "name": "价格预测(旧接口)",
        "method": "GET",
        "path": "/api/predict",
        "params": {"days": 7, "history_days": 30},
        "expected_fields": ["current_price", "predicted_trend", "prediction_days", "predictions", "risk_level", "update_time"],
    },
    {
        "name": "多时间框架预测",
        "method": "GET",
        "path": "/api/predict/multi",
        "params": {},
        "expected_fields": ["timeframes", "update_time"],
    },
    {
        "name": "策略回测",
        "method": "GET",
        "path": "/api/backtest",
        "params": {"days": 30, "initial_capital": 10000},
        "expected_fields": ["initial_capital", "final_capital", "total_return_percent", "total_trades", "win_rate", "sharpe_ratio", "update_time"],
    },
    {
        "name": "预测回测(1d)",
        "method": "GET",
        "path": "/api/backtest/predict",
        "params": {"timeframe": "1d", "initial_capital": 10000},
        "expected_fields": ["timeframe", "total_return_percent", "total_trades", "win_rate", "sharpe_ratio", "update_time"],
    },
    {
        "name": "预测回测(4h)",
        "method": "GET",
        "path": "/api/backtest/predict",
        "params": {"timeframe": "4h", "initial_capital": 10000},
        "expected_fields": ["timeframe", "total_return_percent", "total_trades", "win_rate", "sharpe_ratio", "update_time"],
    },
    {
        "name": "预测回测(1h)",
        "method": "GET",
        "path": "/api/backtest/predict",
        "params": {"timeframe": "1h", "initial_capital": 10000},
        "expected_fields": ["timeframe", "total_return_percent", "total_trades", "win_rate", "sharpe_ratio", "update_time"],
    },
    {
        "name": "市场预警",
        "method": "GET",
        "path": "/api/alerts",
        "params": {},
        "expected_fields": ["alerts", "total_alerts"],
    },
]


# ---------------------------------------------------------------------------
# 校验函数
# ---------------------------------------------------------------------------


def check_response(
    name: str,
    method: str,
    path: str,
    params: dict,
    status_code: int,
    body: Any,
    expected_fields: List[str],
) -> TestResult:
    """校验单个接口的响应。"""
    errors: List[str] = []

    # 1. 状态码检查
    if status_code == 404:
        errors.append(f"HTTP 404 Not Found — 接口路径可能不存在")
    elif status_code == 500:
        errors.append(f"HTTP 500 Internal Server Error — 后端报错")
    elif status_code == 503:
        errors.append(f"HTTP 503 Service Unavailable")
    elif status_code == 429:
        errors.append(f"HTTP 429 Too Many Requests — API 限流")
    elif status_code not in (200, 201):
        errors.append(f"HTTP {status_code} (期望 200/201)")

    # 2. 响应体检查
    if body is None:
        errors.append("响应体为空")
        return {
            "name": name,
            "endpoint": f"{method} {path}",
            "params": params,
            "status": status_code,
            "passed": len(errors) == 0,
            "errors": errors,
            "field_errors": [],
        }

    if isinstance(body, dict):
        # 检查期望字段
        field_errors = []
        for field in expected_fields:
            if field not in body:
                field_errors.append(f"缺少字段: {field}")
            elif body[field] is None:
                field_errors.append(f"字段为 null: {field}")

        # 多时间框架预测特殊校验
        if path == "/api/predict/multi" and "timeframes" in body:
            tfs = body["timeframes"]
            if not isinstance(tfs, list) or len(tfs) == 0:
                field_errors.append("timeframes 为空列表")
            else:
                expected_tfs = {"1h", "4h", "1d"}
                actual_tfs = {tf.get("timeframe") for tf in tfs}
                missing = expected_tfs - actual_tfs
                if missing:
                    field_errors.append(f"缺少时间框架: {missing}")
                for tf in tfs:
                    if "predictions" not in tf or not tf["predictions"]:
                        field_errors.append(f"{tf.get('timeframe')} 的 predictions 为空")

        # 预测回测特殊校验
        if path == "/api/backtest/predict" and "equity_curve" in body:
            if not body["equity_curve"]:
                field_errors.append("equity_curve 为空")

        # 历史数据特殊校验
        if path == "/api/btc/history":
            if body.get("total_points", 0) == 0:
                field_errors.append("total_points 为 0")

        errors.extend(field_errors)

    return {
        "name": name,
        "endpoint": f"{method} {path}",
        "params": params,
        "status": status_code,
        "passed": len(errors) == 0,
        "errors": errors,
        "field_errors": field_errors if field_errors else [],
    }


def run_test(
    client: httpx.Client,
    endpoint: Dict,
    verbose: bool = False,
) -> TestResult:
    """运行单个端点测试。"""
    url = urljoin(_base_url, endpoint["path"])

    if verbose:
        print(f"  → {endpoint['method']} {endpoint['path']}")

    try:
        resp = client.request(
            method=endpoint["method"],
            url=url,
            params=endpoint["params"],
            timeout=30,
        )
        status_code = resp.status_code
        try:
            body = resp.json()
        except Exception:
            body = {"_raw": resp.text}
    except httpx.ConnectError:
        return {
            "name": endpoint["name"],
            "endpoint": f"{endpoint['method']} {endpoint['path']}",
            "params": endpoint["params"],
            "status": 0,
            "passed": False,
            "errors": [f"无法连接 {_base_url} — 请确保后端已启动"],
            "field_errors": [],
        }
    except Exception as e:
        return {
            "name": endpoint["name"],
            "endpoint": f"{endpoint['method']} {endpoint['path']}",
            "params": endpoint["params"],
            "status": 0,
            "passed": False,
            "errors": [f"请求异常: {e}"],
            "field_errors": [],
        }

    return check_response(
        name=endpoint["name"],
        method=endpoint["method"],
        path=endpoint["path"],
        params=endpoint["params"],
        status_code=status_code,
        body=body,
        expected_fields=endpoint["expected_fields"],
    )


# ---------------------------------------------------------------------------
# 报告输出
# ---------------------------------------------------------------------------

PASS_ICON = "✅"
FAIL_ICON = "❌"
SKIP_ICON = "⚠"


import os

def safe_print(text: str):
    """安全打印，兼容 cp932/gbk 等受限终端编码。"""
    try:
        print(text)
    except UnicodeEncodeError:
        # 用当前终端编码重编码，无法编码的字符用 ? 替换
        enc = sys.stdout.encoding or 'utf-8'
        try:
            print(text.encode(enc, errors='replace').decode(enc, errors='replace'))
        except Exception:
            # 终极回退：只保留 ASCII
            safe = text.encode('ascii', errors='replace').decode('ascii')
            print(safe)


def print_report(results: List[TestResult], verbose: bool = False):
    """打印人类可读的测试报告。"""
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed

    safe_print(f"\n{'='*60}")
    safe_print(f"  BTC 测试系统 — API 接口自动化测试报告")
    safe_print(f"{'='*60}")
    safe_print(f"  后端地址: {_base_url}")
    safe_print(f"  测试接口: {total} 个")
    safe_print(f"  运行时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    safe_print(f"{'='*60}\n")

    for i, r in enumerate(results, 1):
        icon = PASS_ICON if r["passed"] else FAIL_ICON
        status_str = f"HTTP {r['status']}" if r["status"] else "连接失败"
        safe_print(f"  {icon} [{i}/{total}] {r['name']}")
        safe_print(f"     {r['endpoint']} → {status_str}")

        if not r["passed"]:
            for err in r["errors"]:
                safe_print(f"     {FAIL_ICON} {err}")
        elif verbose:
            for ferr in r.get("field_errors", []):
                safe_print(f"     {SKIP_ICON} {ferr}")

        safe_print("")

    safe_print(f"{'='*60}")
    if failed == 0:
        safe_print(f"  {PASS_ICON} 全部通过! {passed}/{total} 个接口均返回 200 OK")
    else:
        safe_print(f"  {FAIL_ICON} {failed}/{total} 个接口未通过")
    safe_print(f"{'='*60}")

    return failed == 0


def print_json_report(results: List[TestResult]):
    """输出 JSON 格式报告。"""
    report = {
        "base_url": _base_url,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total": len(results),
        "passed": sum(1 for r in results if r["passed"]),
        "failed": sum(1 for r in results if not r["passed"]),
        "results": results,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="BTC 测试系统 API 接口自动化测试工具")
    parser.add_argument("--base-url", help="后端地址 (默认: http://127.0.0.1:8000)")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出报告")
    parser.add_argument("--verbose", "-v", action="store_true", help="显示详细信息")
    parser.add_argument("--target", "-t", help="只测试指定路径的接口（支持模糊匹配）")
    args = parser.parse_args()

    global _base_url
    if args.base_url:
        _base_url = args.base_url.rstrip("/")

    client = httpx.Client()

    # 先检查能否连接
    try:
        client.get(urljoin(_base_url, "/api/health"), timeout=5)
    except Exception:
        safe_print(f"{FAIL_ICON} 无法连接到 {_base_url}")
        safe_print(f"   请确保后端已启动: cd backend && python main.py")
        sys.exit(1)

    # 过滤目标接口
    targets = [e for e in ENDPOINTS if not args.target or args.target.lower() in e["path"].lower()]
    if not targets:
        safe_print(f"{FAIL_ICON} 未找到匹配 \"{args.target}\" 的接口")
        sys.exit(1)

    if args.target:
        safe_print(f"  过滤: 仅测试匹配 \"{args.target}\" 的接口 ({len(targets)} 个)\n")

    results = []
    for endpoint in targets:
        result = run_test(client, endpoint, verbose=args.verbose)
        results.append(result)

    if args.json:
        print_json_report(results)
    else:
        all_ok = print_report(results, verbose=args.verbose)

    client.close()
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
