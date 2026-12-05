/**
 * 期权数据 API — 从 SQLite 读取乾隆 510050 期权历史
 * 数据表: etf_daily / chain_daily / contract_kline / meta
 */
const path = require('path');
const fs = require('fs');

let Database;
try {
    Database = require('better-sqlite3');
} catch (e) {
    Database = null;
}

const DB_CANDIDATES = [
    path.join(__dirname, 'data', 'ql_510050.sqlite'),
    path.join(__dirname, 'ql_510050.sqlite'),
];

function openDb() {
    if (!Database) return null;
    for (const p of DB_CANDIDATES) {
        if (fs.existsSync(p)) {
            return new Database(p, { readonly: true, fileMustExist: true });
        }
    }
    return null;
}

const db = openDb();

// ===== 免费元信息（引流页） =====
function meta() {
    if (!db) return { available: false, reason: 'database not found' };
    const chainLatest = db.prepare('SELECT MAX(date) d FROM chain_daily').get().d;
    const chainDays = db.prepare('SELECT COUNT(DISTINCT date) n FROM chain_daily').get().n;
    const contracts = db.prepare('SELECT COUNT(DISTINCT code) n FROM chain_daily').get().n;
    const etfLatest = db.prepare('SELECT MAX(date) d FROM etf_daily').get().d;
    return {
        available: true,
        underlying: '510050 上证50ETF期权 (SSE)',
        data_source: 'qianlong quotes center',
        chain: { trading_days: chainDays, latest_date: chainLatest, total_contracts: contracts },
        etf_daily: { latest_date: etfLatest },
        fields_in_chain: [
            'exerciseprice 行权价', 'implvola 隐含波动率', 'delta/gamma/theta/vega/rho 希腊字母',
            'OHLC/成交量/持仓/仓差/结算价',
        ],
        update_note: '每个交易日收盘后增量更新',
    };
}

// ===== 某日期权链（付费） =====
// params: date=YYYYMMDD 必填; moneyness 可选(atm/itm/otm 过滤可后加)
function chain(date) {
    if (!db) throw new Error('database not found');
    const rows = db.prepare(
        `SELECT date, code, code_name, exerciseprice, startdate, enddate, days, cp_type,
                implvola, delta, gamma, theta, vega, rho,
                open, high, low, close, updown, updown_rito,
                volume, amount, position, leavesqty, presettlepx, settleprice
         FROM chain_daily WHERE date = ? ORDER BY cp_type, exerciseprice`).all(date);
    return { date, underlying: '510050', contract_count: rows.length, chain: rows };
}

// ===== 合约日K（付费）— 直接从每日链聚合（链里已含 OHLC/持仓） =====
function kline(code) {
    if (!db) throw new Error('database not found');
    const rows = db.prepare(
        `SELECT date, code, code_name, cp_type, exerciseprice,
                open, high, low, close, updown, updown_rito,
                volume, amount, position, leavesqty, presettlepx, settleprice,
                implvola, delta, gamma, theta, vega, rho
         FROM chain_daily WHERE code = ? ORDER BY date`).all(code);
    return { code, rows: rows.length, kline: rows };
}

// ===== 合约清单（付费） =====
// params: month=YYYYMM 可选(按到期月), cp=C|P 可选
function contracts(month, cp) {
    if (!db) throw new Error('database not found');
    let sql = `SELECT DISTINCT code, code_name, exerciseprice, startdate, enddate, cp_type
               FROM chain_daily`;
    const cond = [], args = [];
    if (month) { cond.push(`enddate LIKE ?`); args.push(`${month}%`); }
    if (cp) { cond.push(`cp_type = ?`); args.push(cp); }
    if (cond.length) sql += ' WHERE ' + cond.join(' AND ');
    sql += ' ORDER BY enddate, exerciseprice, cp_type';
    const rows = db.prepare(sql).all(...args);
    return { filter: { month, cp }, contract_count: rows.length, contracts: rows };
}

// ===== 标的 ETF 日K（付费） =====
// params: beg=YYYYMMDD, end=YYYYMMDD 可选（默认全历史）
function underlying(beg, end) {
    if (!db) throw new Error('database not found');
    const rows = db.prepare(
        `SELECT date, open, high, low, close, updown, updown_rito, volume, amount
         FROM etf_daily WHERE date >= ? AND date <= ? ORDER BY date`)
        .all(beg || '19900101', end || '20991231');
    return { underlying: '510050', beg: beg || 'full', rows: rows.length, daily: rows };
}

module.exports = { db, meta, chain, kline, contracts, underlying };
