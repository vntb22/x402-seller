#!/usr/bin/env python3
"""乾隆期权数据增量抓取 — 自包含版（供 GitHub Actions / 本地手动）

协议（已验证）：
  POST http://qloptwebsrv1.qianlong.com.cn:7654/apis
  - GetHisData:     {"purpose":"GetHisData","Market":M,"Code":C,"cycType":1,"begTime":"0","endTime":"0"}
  - GetDayCodeInfo: {"purpose":"GetDayCodeInfo","Date":D,"Code":C,"Market":M}
市场号: 0=沪市ETF日K, 27=沪市期权(链+合约日K)

用法:
  python3 scripts/fetch_510050.py daily   # 增量: 补链数据最新日之后的交易日
  python3 scripts/fetch_510050.py full    # 全量重抓（含ETF日K）
"""
import json
import os
import sqlite3
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

URL = "http://qloptwebsrv1.qianlong.com.cn:7654/apis"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "ql_510050.sqlite")
ETF_CODE = "510050"
M_ETF, M_OPT = 0, 27
START = "20150209"


def post(payload, timeout=10, retries=3):
    import time
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                URL, data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.loads(r.read().decode())
            if resp.get("status") == 0:
                return resp.get("data")
            time.sleep(0.5 * (attempt + 1))
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    return None


def num(r, f):
    v = r.get(f)
    return float(v) if v not in (None, "") else None


def fetch_chain_one(day):
    data = post({"purpose": "GetDayCodeInfo", "Date": day, "Code": ETF_CODE, "Market": M_OPT})
    if not data:
        return day, None
    out = []
    for side_key, cp in (("B", "C"), ("S", "P")):
        for r in data.get(side_key, []):
            close = num(r, "close")
            if close is None or close <= 0:
                continue  # 无成交合约跳过
            out.append((
                day, r.get("code"), r.get("codeName"), num(r, "exerciseprice"),
                r.get("startdate"), r.get("enddate"),
                int(r["days"]) if r.get("days") not in (None, "") else None,
                cp,
                num(r, "implvola"), num(r, "delta"), num(r, "gamma"),
                num(r, "theta"), num(r, "vega"), num(r, "rh0"),
                num(r, "open"), num(r, "high"), num(r, "low"), close,
                num(r, "upDown"), num(r, "upDownRito"),
                num(r, "volume"), num(r, "amount"),
                num(r, "position"), num(r, "leavesqty"),
                num(r, "presettlepx"), num(r, "settleprice"),
            ))
    return day, out


def fetch_etf(conn):
    data = post({"purpose": "GetHisData", "Market": M_ETF, "Code": ETF_CODE,
                 "cycType": 1, "begTime": "0", "endTime": "0"})
    rows = [(r["datetime"], num(r, "open"), num(r, "high"), num(r, "low"), num(r, "close"),
             num(r, "upDown"), num(r, "upDownRito"), num(r, "volume"), num(r, "amount"))
            for r in data]
    conn.executemany("INSERT OR REPLACE INTO etf_daily VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    return sorted(r[0] for r in rows if r[0] >= START)


def insert_chain(conn, rows):
    conn.executemany(
        "INSERT OR REPLACE INTO chain_daily VALUES (%s)" % ",".join("?" * 26), rows)
    conn.commit()


def fetch_chains(conn, days):
    todo = [d for d in days if d not in {r[0] for r in conn.execute("SELECT DISTINCT date FROM chain_daily")}]
    print(f"待抓 {len(todo)} 天: {todo[:3]}...{todo[-3:] if len(todo) > 3 else ''}")
    n_ok = 0
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch_chain_one, d): d for d in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            day, rows = fut.result()
            if rows:
                insert_chain(conn, rows)
                n_ok += 1
            if i % 100 == 0:
                print(f"  {i}/{len(todo)}")
    print(f"完成 {n_ok} 天")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS etf_daily (
        date TEXT PRIMARY KEY, open REAL, high REAL, low REAL, close REAL,
        updown REAL, updown_rito REAL, volume REAL, amount REAL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS chain_daily (
        date TEXT, code TEXT, code_name TEXT, exerciseprice REAL, startdate TEXT,
        enddate TEXT, days INTEGER, cp_type TEXT, implvola REAL, delta REAL,
        gamma REAL, theta REAL, vega REAL, rho REAL,
        open REAL, high REAL, low REAL, close REAL, updown REAL, updown_rito REAL,
        volume REAL, amount REAL, position REAL, leavesqty REAL,
        presettlepx REAL, settleprice REAL,
        PRIMARY KEY (date, code))""")
    conn.commit()
    return conn


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "daily"
    conn = init_db()
    if mode == "full":
        trade_days = fetch_etf(conn)
        fetch_chains(conn, trade_days)
    else:
        import datetime
        last = conn.execute("SELECT MAX(date) FROM chain_daily").fetchone()[0]
        today = datetime.date.today().strftime("%Y%m%d")
        d = datetime.date(int(last[:4]), int(last[4:6]), int(last[6:]))
        days = []
        while d.strftime("%Y%m%d") <= today:
            if d.weekday() < 5:
                days.append(d.strftime("%Y%m%d"))
            d += datetime.timedelta(days=1)
        fetch_chains(conn, days[1:])  # 去掉已有 last 当天
    for t in ("etf_daily", "chain_daily"):
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        latest = conn.execute(f"SELECT MAX(date) FROM {t}").fetchone()[0]
        print(f"{t}: {n} rows, latest={latest}")
    conn.close()
    print("DONE")


if __name__ == "__main__":
    main()
