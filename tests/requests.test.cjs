// Exercise the actual registered client's network retry boundary in isolation.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { webcrypto } = require('node:crypto');
const source = fs.readFileSync('frontend_phase1/secure.js', 'utf8');
const start = source.indexOf('async function api(');
const end = source.indexOf('function tell(', start);
assert.ok(start > 0 && end > start);
const calls = [];
const context = vm.createContext({
    base: '/workspaces',
    csrf: 'token',
    crypto: webcrypto,
    fetch: async (url, request) => {
        calls.push({url, ...request});
        if (calls.length === 1 || url.endsWith('/logout')) throw Error('Offline');
        return {ok: true, json: async () => ({version: 2})};
    },
});
vm.runInContext(source.slice(start, end), context);
(async () => {
    const data = {action: 'pause', version: 1};
    await context.api('/workspaces/id', data);
    assert.equal(calls.length, 2);
    assert.deepEqual(calls[0], calls[1]);
    const key = calls[0].headers['Idempotency-Key'];
    assert.equal(key.length, 36);
    await context.api('/workspaces/id', data);
    assert.notEqual(calls[2].headers['Idempotency-Key'], key);
    await assert.rejects(context.api('/auth/logout', {}), /Offline/);
    assert.equal(calls.length, 4);
    assert.equal(calls[3].headers['Idempotency-Key'], undefined);
    console.log('PASS registered commands reuse operation keys only on transport retry');
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
