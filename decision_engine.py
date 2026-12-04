#!/usr/bin/env python3
"""
x402 Seller 决策引擎 - 每天自动跑一次
读取 analytics 数据 → 判断什么有效 → 输出下一轮行动
"""

import json
import os
from datetime import datetime, timedelta
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(SCRIPT_DIR, "analytics_log.json")
DECISIONS_FILE = os.path.join(SCRIPT_DIR, "decisions_log.json")


def load_logs():
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE) as f:
            return json.load(f)
    return []


def analyze(logs):
    if not logs:
        return {
            "ts": datetime.now().isoformat(),
            "summary": {
                "total_requests": 0,
                "real_agent_requests": 0,
                "crawler_requests": 0,
                "total_paid": 0,
                "conversion_rate": 0,
            },
            "endpoint_stats": {},
            "actions": [{
                "type": "deploy_and_seed",
                "reason": "no data yet - need to deploy and self-seed first",
            }],
        }

    # 按 endpoint 分组
    by_endpoint = defaultdict(lambda: {"total": 0, "paid": 0, "crawler": 0})

    for entry in logs:
        path = entry.get("path", "")
        if path.startswith("/api/"):
            by_endpoint[path]["total"] += 1
            if entry.get("isPaid"):
                by_endpoint[path]["paid"] += 1
            if entry.get("isCrawler"):
                by_endpoint[path]["crawler"] += 1

    total_requests = len(logs)
    total_paid = sum(1 for l in logs if l.get("isPaid"))
    total_crawler = sum(1 for l in logs if l.get("isCrawler"))
    real_agent = total_requests - total_crawler
    conversion_rate = total_paid / max(real_agent, 1)

    # 决策规则
    decision = {
        "ts": datetime.now().isoformat(),
        "summary": {
            "total_requests": total_requests,
            "real_agent_requests": real_agent,
            "crawler_requests": total_crawler,
            "total_paid": total_paid,
            "conversion_rate": round(conversion_rate, 4),
        },
        "endpoint_stats": dict(by_endpoint),
        "actions": [],
    }

    # 规则 1：如果某个 endpoint 有 ≥ 2 个真实付费 → 保留+扩写
    for ep, stats in by_endpoint.items():
        real = stats["total"] - stats["crawler"]
        if stats["paid"] >= 2 and real >= 5:
            decision["actions"].append({
                "type": "amplify",
                "endpoint": ep,
                "reason": f"{stats['paid']} paid from {real} real-agent requests",
            })

    # 规则 2：如果转化率 < 0.1% → 降价
    if conversion_rate < 0.001 and total_requests > 100:
        decision["actions"].append({
            "type": "lower_prices",
            "reason": f"conversion rate {conversion_rate:.4f} < 0.001",
        })

    # 规则 3：如果 crawler 占比 > 90% → 优化 agent discovery
    if total_crawler / max(total_requests, 1) > 0.9 and total_requests > 50:
        decision["actions"].append({
            "type": "improve_discovery",
            "reason": f"crawler ratio {total_crawler/total_requests:.2%}",
        })

    # 规则 4：如果完全没流量 → 换数据源
    if total_requests < 5 and datetime.now() - timedelta(days=1):
        decision["actions"].append({
            "type": "experimental_endpoint",
            "reason": "no traffic signal after 24h",
        })

    if not decision["actions"]:
        decision["actions"].append({
            "type": "monitor",
            "reason": "no clear signal yet, continue observing",
        })

    return decision


def main():
    logs = load_logs()
    decision = analyze(logs)

    # 保存决策
    decisions = []
    if os.path.exists(DECISIONS_FILE):
        with open(DECISIONS_FILE) as f:
            decisions = json.load(f)
    decisions.append(decision)
    with open(DECISIONS_FILE, "w") as f:
        json.dump(decisions[-30:], f, indent=2)  # 保留最近 30 条

    # 打印给人看
    print("\n" + "=" * 60)
    print(f"📊 Decision Engine Report — {decision['ts']}")
    print("=" * 60)
    s = decision["summary"]
    print(f"   Total requests:    {s['total_requests']}")
    print(f"   Real agent hits:    {s['real_agent_requests']}")
    print(f"   Crawler/probe hits: {s['crawler_requests']}")
    print(f"   Total paid:         {s['total_paid']}")
    print(f"   Conversion rate:    {s['conversion_rate']:.4f}")
    print("-" * 60)
    print("📋 Endpoint stats:")
    for ep, stats in decision["endpoint_stats"].items():
        real = stats["total"] - stats["crawler"]
        print(f"   {ep:40s} total={stats['total']:4d} real={real:3d} paid={stats['paid']:2d}")
    print("-" * 60)
    print("🎯 Recommended actions:")
    for action in decision["actions"]:
        print(f"   [{action['type']:20s}] {action['reason']}")
        if "endpoint" in action:
            print(f"              → {action['endpoint']}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
