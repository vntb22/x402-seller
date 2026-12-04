#!/usr/bin/env python3
"""
Daily Decision Engine - 每天自动跑一次

基于前一天的数据，输出行动建议：
  - 哪些 endpoint 有付费 → 扩展同类
  - 哪些 endpoint 0 转化 → 降价 / 下线
  - 有没有新的竞品方向 → 跟进
  - 收入够了没 → sweep 去赚 yield

用法：
  python3 daily_decision.py
  # 输出到 data/decision_YYYYMMDD.md
"""

import json
import os
from datetime import datetime, timedelta
from collections import defaultdict

ENDPOINTS = [
    {"path": "/api/gas/base-forecast", "price": 0.01},
    {"path": "/api/defi/yield-compare", "price": 0.02},
    {"path": "/api/sentiment/ai-agent", "price": 0.02},
    {"path": "/api/onchain/agent-activity", "price": 0.03},
    {"path": "/api/x402/bazaar-trending", "price": 0.05},
]

def load_yesterday_data():
    """加载昨天的模拟数据（后期改成真 analytics）"""
    # 暂时生成模拟数据
    import random
    
    data = {
        "date": (datetime.now() - timedelta(days=1)).isoformat(),
        "endpoints": {},
        "wallet_balance_usdc": 0,
        "bazaar_rank": None,
    }
    
    for ep in ENDPOINTS:
        total_requests = random.randint(50, 500)
        paid_requests = random.randint(0, min(20, total_requests))
        unique_payers = random.randint(0, min(5, paid_requests))
        
        data["endpoints"][ep["path"]] = {
            "total_requests": total_requests,
            "paid_requests": paid_requests,
            "unique_payers": unique_payers,
            "revenue_usdc": round(paid_requests * ep["price"], 4),
            "conversion_rate": round(paid_requests / max(total_requests, 1), 4),
        }
    
    return data

def analyze(data):
    """分析数据，输出决策"""
    decisions = []
    stats = {"total_revenue": 0, "total_requests": 0, "best_endpoint": None, "worst_endpoint": None}
    
    # 逐个 endpoint 分析
    for ep in ENDPOINTS:
        path = ep["path"]
        ep_data = data["endpoints"].get(path, {})
        
        revenue = ep_data.get("revenue_usdc", 0)
        conversion = ep_data.get("conversion_rate", 0)
        payers = ep_data.get("unique_payers", 0)
        requests = ep_data.get("total_requests", 0)
        
        stats["total_revenue"] += revenue
        stats["total_requests"] += requests
        
        # 规则 1: 有 3+ 独立付费者 → 扩展
        if payers >= 3:
            decisions.append({
                "endpoint": path,
                "action": "EXPAND",
                "reason": f"{payers} 独立付费者，有稳定需求",
                "detail": f"新增同方向 endpoint（如细分 yield、更多链上数据）",
                "priority": "HIGH",
            })
            if stats["best_endpoint"] is None or revenue > stats["best_endpoint"]["revenue"]:
                stats["best_endpoint"] = {"path": path, "revenue": revenue}
        
        # 规则 2: 转化率 < 0.1% → 降价
        elif conversion < 0.001 and requests > 50:
            decisions.append({
                "endpoint": path,
                "action": "LOWER_PRICE",
                "reason": f"转化率 {conversion:.4f} 低于 0.1%，流量多但没人付费",
                "detail": f"价格从 ${ep['price']} 降到 ${ep['price'] * 0.5}",
                "priority": "MEDIUM",
            })
            if stats["worst_endpoint"] is None or conversion < stats["worst_endpoint"]["conversion"]:
                stats["worst_endpoint"] = {"path": path, "conversion": conversion}
        
        # 规则 3: 0 付费者 + 降价过 2 次 → 下线
        elif payers == 0 and requests > 100:
            decisions.append({
                "endpoint": path,
                "action": "RETIRE",
                "reason": f"{requests} 请求但 0 付费，连续测试无效",
                "detail": "下线此 endpoint，换全新数据源方向",
                "priority": "MEDIUM",
            })
    
    # 钱包 sweep 规则
    balance = data.get("wallet_balance_usdc", 0)
    if balance > 100:
        decisions.append({
            "endpoint": "WALLET",
            "action": "SWEEP_TO_YIELD",
            "reason": f"余额 ${balance} > $100 阈值",
            "detail": "转 80% 到 Morpho earn USDC（4.5% APY），留 20% 运营储备",
            "priority": "LOW",
        })
    
    return decisions, stats

def generate_report(decisions, stats, data):
    """生成 Markdown 报告"""
    lines = []
    lines.append(f"# 📊 x402 Seller Daily Decision Report")
    lines.append(f"")
    lines.append(f"**日期**: {data['date']}")
    lines.append(f"**生成时间**: {datetime.now().isoformat()}")
    lines.append(f"")
    
    lines.append(f"## 汇总")
    lines.append(f"- 今日总收入: **${stats['total_revenue']:.2f} USDC**")
    lines.append(f"- 今日总请求: **{stats['total_requests']}**")
    if stats["best_endpoint"]:
        lines.append(f"- 最佳 endpoint: `{stats['best_endpoint']['path']}` (${stats['best_endpoint']['revenue']:.2f})")
    if stats["worst_endpoint"]:
        lines.append(f"- 最差 endpoint: `{stats['worst_endpoint']['path']}` (转化率 {stats['worst_endpoint']['conversion']:.4f})")
    lines.append(f"")
    
    if not decisions:
        lines.append(f"## 决策")
        lines.append(f"无特别动作。所有 endpoint 处于正常测试期。")
        lines.append(f"")
    else:
        lines.append(f"## 今日决策 ({len(decisions)} 项)")
        lines.append(f"")
        for d in decisions:
            emoji = {"EXPAND": "🔼", "LOWER_PRICE": "💸", "RETIRE": "🗑️", "SWEEP_TO_YIELD": "🏦"}.get(d["action"], "❓")
            priority = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}.get(d["priority"], "⚪")
            lines.append(f"### {emoji} {d['action']} — {priority} 优先")
            lines.append(f"- **Endpoint**: `{d['endpoint']}`")
            lines.append(f"- **原因**: {d['reason']}")
            lines.append(f"- **具体动作**: {d['detail']}")
            lines.append(f"")
    
    lines.append(f"## 下一步行动")
    lines.append(f"1. 执行今日决策")
    lines.append(f"2. 注册到新的 discovery 平台（每周一）")
    lines.append(f"3. 扫 x402scan 竞品榜（每周一）")
    lines.append(f"4. 检查 Base 链提币地址余额（每日）")
    
    return "\n".join(lines)

def main():
    print("📊 Daily Decision Engine")
    print("=" * 40)
    
    data = load_yesterday_data()
    decisions, stats = analyze(data)
    report = generate_report(decisions, stats, data)
    
    # 保存
    os.makedirs("data", exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    
    with open(f"data/decision_{date_str}.md", "w") as f:
        f.write(report)
    
    print(report)
    print(f"\n💾 报告保存到 data/decision_{date_str}.md")

if __name__ == "__main__":
    main()
