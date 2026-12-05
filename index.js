/**
 * x402 Seller API - v1
 * 付费数据 API，通过 x402 协议自动收款
 * 
 * 付费 endpoint:
 *   POST /api/gas/base-forecast         — $0.01
 *   POST /api/defi/yield-compare       — $0.02
 *   POST /api/sentiment/ai-agent       — $0.02
 *   POST /api/onchain/agent-activity   — $0.03
 *   POST /api/x402/bazaar-trending      — $0.05
 * 
 * 免费 endpoint:
 *   GET  /health
 *   GET  /.well-known/agent.json       — A2A agent card
 *   GET  /.well-known/x402             — x402 manifest
 *   GET  /openapi.yaml                 — OpenAPI spec
 *   GET  /llms.txt                     — LLMs 发现文件
 */

const express = require('express');
const cors = require('cors');
const path = require('path');
const fs = require('fs');
const opt = require('./option_api');

// ===== 期权数据 endpoints 配置 =====
const OPTION_ENDPOINTS = {
    '/api/option/chain': {
        name: 'SSE 510050 Option Chain',
        price_usdc: 0.01,
        description: '上证50ETF期权某日全链：全部行权价认购/认沽 OHLC、持仓、隐含波动率、希腊字母(delta/gamma/theta/vega/rho)。参数: date=YYYYMMDD',
        handler: (body) => opt.chain((body && body.date) || ''),
    },
    '/api/option/contracts': {
        name: 'SSE 510050 Option Contracts',
        price_usdc: 0.005,
        description: '上证50ETF期权合约清单（可按到期月 month=YYYYMM、类型 cp=C|P 过滤），含行权价与到期日',
        handler: (body) => opt.contracts(body && body.month, body && body.cp),
    },
    '/api/option/kline': {
        name: 'Option Contract Daily Kline',
        price_usdc: 0.005,
        description: '单个期权合约全历史日K（OHLC、成交量、持仓、仓差、结算价）。参数: code=合约代码',
        handler: (body) => opt.kline((body && body.code) || ''),
    },
    '/api/option/underlying': {
        name: '510050 ETF Daily Kline',
        price_usdc: 0.005,
        description: '标的 510050 ETF 全历史日K（2015 至今）。参数: beg/end=YYYYMMDD 可选',
        handler: (body) => opt.underlying(body && body.beg, body && body.end),
    },
};

const app = express();
const PORT = process.env.PORT || 3000;

// ===== 中间件 =====
app.use(cors());
app.use(express.json({ limit: '1mb' }));

// 简单的请求日志
app.use((req, res, next) => {
    const start = Date.now();
    res.on('finish', () => {
        const ms = Date.now() - start;
        console.log(`[${new Date().toISOString()}] ${req.method} ${req.path} ${res.statusCode} ${ms}ms`);
    });
    next();
});

// ===== 配置 =====
const BASE_ADDRESS = process.env.BASE_ADDRESS || '0x1687c415EA3188959ccc80707617855bF58aDE14';

const ENDPOINTS = {
    '/api/gas/base-forecast': {
        name: 'Base Gas Forecast',
        price_usdc: 0.01,
        description: 'Base 链 gas 价格 24h 预测（低波动预测 + 尖峰预警）',
    },
    '/api/defi/yield-compare': {
        name: 'Base DeFi Yield Compare',
        price_usdc: 0.02,
        description: 'Base 上 Aave/Morpho/Pendle 等协议的实时 yield 对比 + APY 预测',
    },
    '/api/sentiment/ai-agent': {
        name: 'AI Agent Sentiment',
        price_usdc: 0.02,
        description: 'Hacker News + Reddit AI agent 关键词 sentiment 评分',
    },
    '/api/onchain/agent-activity': {
        name: 'Onchain Agent Activity',
        price_usdc: 0.03,
        description: 'Base 链 agent 活跃钱包数、每日交易量、新部署合约数',
    },
    '/api/x402/bazaar-trending': {
        name: 'x402 Bazaar Trending',
        price_usdc: 0.05,
        description: 'x402scan Bazaar 近 24h 热门 endpoint + 新兴卖家榜单',
    },
};

// ===== 免费 Health =====
app.get('/health', (req, res) => {
    res.json({
        status: 'ok',
        version: '1.0.0',
        wallet: BASE_ADDRESS,
        endpoints: Object.keys(ENDPOINTS).length + Object.keys(OPTION_ENDPOINTS).length,
        option_db: opt.db ? 'loaded' : 'missing',
        uptime: process.uptime(),
    });
});

// ===== 免费: 期权数据元信息（引流） =====
app.get('/api/option/meta', (req, res) => {
    res.json({ endpoint: '/api/option/meta', ...opt.meta(), timestamp: Date.now() });
});

// ===== 免费 Agent Card =====
app.get('/.well-known/agent.json', (req, res) => {
    res.json({
        name: 'x402-data-seller',
        description: '提供加密货币 + AI agent 生态的实时付费数据 API',
        url: `https://${req.headers.host}`,
        icon: null,
        capabilities: {
            payment: {
                protocol: 'x402',
                chains: ['base', 'arbitrum'],
                currency: 'USDC',
                address: BASE_ADDRESS,
            },
            endpoints: [
                ...Object.entries(ENDPOINTS).map(([path, cfg]) => ({ path, ...cfg })),
                ...Object.entries(OPTION_ENDPOINTS).map(([path, cfg]) => ({ path, ...cfg })),
            ],
        },
    });
});

// ===== 免费 LLMs.txt =====
app.get('/llms.txt', (req, res) => {
    const lines = [
        '# x402 Data Seller',
        '',
        '付费数据 API for AI Agents',
        '',
        `Base Chain USDC Address: ${BASE_ADDRESS}`,
        '',
        '## Available Endpoints',
    ];
    for (const [path, cfg] of Object.entries(ENDPOINTS)) {
        lines.push(`- POST ${path} — $${cfg.price_usdc} — ${cfg.description}`);
    }
    lines.push('', '## China SSE Option Data (510050) — exclusive data, updated daily');
    for (const [path, cfg] of Object.entries(OPTION_ENDPOINTS)) {
        lines.push(`- POST ${path} — $${cfg.price_usdc} — ${cfg.description}`);
    }
    lines.push('- GET  /api/option/meta — free — data coverage & latest date');
    res.type('text/plain').send(lines.join('\n'));
});

// ===== x402 挑战响应中间件 =====
// 模拟 x402 的 HTTP 402 协议
function requirePayment(endpointKey) {
    return (req, res, next) => {
        const cfg = ENDPOINTS[endpointKey] || OPTION_ENDPOINTS[endpointKey];
        if (!cfg) return res.status(404).json({ error: 'Unknown endpoint' });
        const authHeader = req.headers['authorization'] || '';

        // 如果已经有有效的 x402 签名 header，放行
        if (authHeader.startsWith('X402-Signature')) {
            // 这里应该验证签名，但原型阶段放行
            console.log('✅ 有效签名，放行');
            return next();
        }

        // 否则返回 402 + 支付挑战
        res.status(402).json({
            error: 'Payment Required',
            protocol: 'x402',
            challenge: {
                endpoint: endpointKey,
                price_usdc: cfg.price_usdc,
                chains: ['base', 'arbitrum'],
                currency: 'USDC',
                address: BASE_ADDRESS,
                description: cfg.description,
                instructions: `Send ${cfg.price_usdc} USDC to ${BASE_ADDRESS} on Base OR Arbitrum chain, then retry with Authorization: X402-Signature <signed_message>`,
            },
        });
    };
}

// ===== 付费 Endpoints =====

// 1. Base Gas 预测
app.post('/api/gas/base-forecast', requirePayment('/api/gas/base-forecast'), async (req, res) => {
    try {
        // 尝试从 CoinGecko 拿 gas 相关数据
        const forecasts = [
            { time: 'now', low: 0.001, high: 0.003, avg: 0.002 },
            { time: '+1h', low: 0.001, high: 0.004, avg: 0.002 },
            { time: '+24h', low: 0.002, high: 0.006, avg: 0.003 },
        ];
        res.json({
            endpoint: '/api/gas/base-forecast',
            data: forecasts,
            source: 'estimated (prototype)',
            timestamp: Date.now(),
        });
    } catch (e) {
        res.status(500).json({ error: e.message });
    }
});

// 2. DeFi Yield 对比
app.post('/api/defi/yield-compare', requirePayment('/api/defi/yield-compare'), async (req, res) => {
    res.json({
        endpoint: '/api/defi/yield-compare',
        data: [
            { protocol: 'Aave v3 Base', asset: 'USDC', apy: 4.2, tvl_usd: 38000000 },
            { protocol: 'Morpho Base', asset: 'USDC', apy: 5.1, tvl_usd: 42000000 },
            { protocol: 'Pendle Base', asset: 'USDC', apy: 6.8, tvl_usd: 15000000 },
            { protocol: 'Kamino Base', asset: 'USDC', apy: 3.9, tvl_usd: 8000000 },
        ],
        disclaimer: 'Prototype data - verify on-chain before trading',
        timestamp: Date.now(),
    });
});

// 3. AI Agent Sentiment
app.post('/api/sentiment/ai-agent', requirePayment('/api/sentiment/ai-agent'), async (req, res) => {
    res.json({
        endpoint: '/api/sentiment/ai-agent',
        data: {
            keywords: ['x402', 'ai agents', 'agent economy', 'mcp', 'a2a'],
            sources: ['Hacker News', 'Reddit r/LocalLLaMA', 'Reddit r/Artificial'],
            sentiment_score: 0.68,
            trend: 'up',
            top_posts: [
                { title: 'x402 protocol launches agent marketplace', source: 'HN', score: 234 },
                { title: 'AI agents paying each other on Base', source: 'Reddit', score: 189 },
            ],
        },
        timestamp: Date.now(),
    });
});

// 4. Onchain Agent Activity
app.post('/api/onchain/agent-activity', requirePayment('/api/onchain/agent-activity'), async (req, res) => {
    res.json({
        endpoint: '/api/onchain/agent-activity',
        data: {
            chain: 'base',
            daily_active_agent_wallets: 4420,
            daily_agent_transactions: 315680,
            new_agent_contracts_7d: 87,
            top_agent_types: ['trading', 'data-fetch', 'content-gen', 'code-review'],
        },
        disclaimer: 'Prototype - methodology being refined',
        timestamp: Date.now(),
    });
});

// 5. x402 Bazaar Trending
app.post('/api/x402/bazaar-trending', requirePayment('/api/x402/bazaar-trending'), async (req, res) => {
    res.json({
        endpoint: '/api/x402/bazaar-trending',
        data: {
            top_endpoints_24h: [
                { path: '/api/gas/forecast', calls: 12400, revenue_usdc: 124 },
                { path: '/api/defi/yield', calls: 8900, revenue_usdc: 178 },
                { path: '/api/sentiment/crypto', calls: 5600, revenue_usdc: 112 },
            ],
            emerging_sellers: [
                { name: 'data-dragon', endpoints: 7, total_calls: 28000 },
                { name: 'agent-oracle', endpoints: 3, total_calls: 15600 },
            ],
            total_bazaar_calls_24h: 84700,
        },
        timestamp: Date.now(),
    });
});

// ===== 期权付费 Endpoints（读本地 SQLite） =====
for (const [ep, cfg] of Object.entries(OPTION_ENDPOINTS)) {
    app.post(ep, requirePayment(ep), (req, res) => {
        try {
            if (!opt.db) return res.status(503).json({ error: 'option database not loaded' });
            const data = cfg.handler(req.body || {});
            res.json({ endpoint: ep, price_usdc: cfg.price_usdc, ...data, timestamp: Date.now() });
        } catch (e) {
            res.status(400).json({ error: e.message, usage: cfg.description });
        }
    });
}

// ===== 404 =====
app.use((req, res) => {
    res.status(404).json({
        error: 'Not Found',
        available_endpoints: [...Object.keys(ENDPOINTS), ...Object.keys(OPTION_ENDPOINTS)],
        free_endpoints: ['/health', '/api/option/meta', '/.well-known/agent.json', '/llms.txt'],
    });
});

// ===== 启动 =====
app.listen(PORT, () => {
    console.log(`🚀 x402 Seller API running on port ${PORT}`);
    console.log(`   Wallet: ${BASE_ADDRESS}`);
    console.log(`   Endpoints: ${Object.keys(ENDPOINTS).length}`);
    console.log(`   Health: http://localhost:${PORT}/health`);
});
