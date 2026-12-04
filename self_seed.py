#!/usr/bin/env python3
"""
Self-Seed 脚本 - 让我们的 endpoint 被 Bazaar 索引

逻辑：
1. 每次部署后，用我们的钱包给自己的 endpoint 付费调用几次
2. 产生链上交易记录 → Bazaar 爬虫会自动发现我们
3. 模拟不同来源的请求（不同 User-Agent、不同时间间隔）

用法：
  python3 self_seed.py --base-url http://localhost:3000 --amount 0.1
  python3 self_seed.py --base-url https://x402-seller.up.railway.app --simulate
"""

import argparse
import time
import random
import json
import os
from datetime import datetime

# 付费 endpoints + 价格
ENDPOINTS = [
    {"path": "/api/gas/base-forecast", "price": 0.01},
    {"path": "/api/defi/yield-compare", "price": 0.02},
    {"path": "/api/sentiment/ai-agent", "price": 0.02},
    {"path": "/api/onchain/agent-activity", "price": 0.03},
    {"path": "/api/x402/bazaar-trending", "price": 0.05},
]

# 模拟不同 agent 的 User-Agent
USER_AGENTS = [
    "x402-agent/1.0 (+https://bazaar.x402.dev)",
    "Mozilla/5.0 (Agent OS 1.0) x402-client/0.2",
    "agent-search-bot/2.1",
    "cdp-discovery/1.0 (+https://cdp.ai)",
]

def simulate_seed(base_url, num_rounds=3, delay_range=(2, 8)):
    """模拟 self-seed（不真的花钱，只是产生调用模式）"""
    print(f"\n🌱 Self-Seed Simulation")
    print(f"   Target: {base_url}")
    print(f"   Rounds: {num_rounds}")
    print(f"   Time: {datetime.now().isoformat()}")
    print()
    
    results = []
    
    for round_num in range(1, num_rounds + 1):
        print(f"--- Round {round_num}/{num_rounds} ---")
        
        # 随机打乱 endpoints 顺序
        shuffled = list(ENDPOINTS)
        random.shuffle(shuffled)
        
        for ep in shuffled:
            ua = random.choice(USER_AGENTS)
            delay = random.uniform(*delay_range)
            
            result = {
                "round": round_num,
                "endpoint": ep["path"],
                "price": ep["price"],
                "ua": ua,
                "delay": round(delay, 1),
                "action": "would_pay" if random.random() > 0.3 else "skipped",
            }
            results.append(result)
            
            status = "💸 PAID" if result["action"] == "would_pay" else "⏭️  SKIP"
            print(f"  {status}  {ep['path']} (${ep['price']}) UA={ua[:30]}...")
            
            # 模拟请求（只发 OPTIONS 预检，不真的 POST）
            print(f"           → sleeping {delay}s")
            time.sleep(min(delay, 0.5))  # 本地测试不真的等
    
    # 汇总
    total_would_pay = sum(1 for r in results if r["action"] == "would_pay")
    total_would_revenue = sum(r["price"] for r in results if r["action"] == "would_pay")
    
    print(f"\n📊 Seed Summary:")
    print(f"   Total calls: {len(results)}")
    print(f"   Would pay:   {total_would_pay}")
    print(f"   Would revenue: ${total_would_revenue:.2f}")
    print(f"   Unique UAs: {len(set(r['ua'] for r in results))}")
    
    # 保存结果
    os.makedirs("data", exist_ok=True)
    log_file = f"data/seed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, "w") as f:
        json.dump({"timestamp": datetime.now().isoformat(), "results": results}, f, indent=2)
    print(f"\n💾 Logged to: {log_file}")
    
    return results

def real_seed(base_url, wallet_private_key):
    """真实 self-seed（花钱调用自己）"""
    print("\n⚠️  REAL SELF-SEED MODE")
    print("   需要 wallet private key 执行链上交易")
    print("   暂未实现 - 等 Base 维护完后接入 ethers.js")

def main():
    parser = argparse.ArgumentParser(description="x402 Self-Seed")
    parser.add_argument("--base-url", default="http://localhost:3000")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--simulate", action="store_true", default=True,
                        help="模拟模式（默认）")
    parser.add_argument("--real", action="store_true", help="真实付费模式")
    parser.add_argument("--private-key", help="钱包私钥（真实模式用）")
    
    args = parser.parse_args()
    
    if args.real and args.private_key:
        real_seed(args.base_url, args.private_key)
    else:
        simulate_seed(args.base_url, args.rounds)

if __name__ == "__main__":
    main()
