const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const create = require('../api-client.js');
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, '../docs/workspace-example.json'), 'utf8'));
const calls = [];
global.fetch = async (url, opt) => { calls.push({ url, opt }); if (url.endsWith('/workspace'))
    return new Response(JSON.stringify(fixture)); if (url.endsWith('/jobs/quote'))
    return new Response(JSON.stringify({ quoteId: 'Q-1', estimatedRows: 6, maxReservation: 15000 })); if (url.endsWith('/jobs'))
    return new Response(JSON.stringify({ id: 'JOB-TEST' })); if (url.endsWith('/cancel'))
    return new Response(JSON.stringify({ message: 'Conflict' }), { status: 409 }); return new Response(JSON.stringify({ ok: true })); };
(async () => { const a = create({ baseUrl: '/api/v1' }, { fields: [], spec: {} }); await a.refresh(); assert.equal(a.view().company, 'Mekar Teknik'); assert.equal(a.getJob('JOB-104').rows.filter(r => r.status === 'Verified').length, 2); let q = await a.quoteJob({ name: 'Test', supplier: 'Synthetic', price: 2500, ruleId: 'RULE-001' }); assert.equal(q.quoteId, 'Q-1'); assert.ok(calls.at(-1).opt.body instanceof FormData); assert.equal(await a.addJob({ quoteId: q.quoteId, rows: ['NEVER SEND'] }), 'JOB-TEST'); let submit = calls.find(c => c.url.endsWith('/jobs')); assert.deepEqual(JSON.parse(submit.opt.body), { quoteId: 'Q-1' }); assert.equal(submit.opt.headers['X-CSRF-Token'], fixture.csrfToken); assert.ok(submit.opt.headers['Idempotency-Key']); await assert.rejects(() => a.cancel('JOB-104'), /Conflict/); assert.throws(() => create({ baseUrl: 'https://example.com' }, { fields: [], spec: {} })); console.log('PASS: HTTP adapter snapshot, quote, submit, headers, conflict and same-origin configuration.'); })().catch(e => { console.error(e); process.exitCode = 1; });
