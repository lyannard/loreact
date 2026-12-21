const assert = require('node:assert/strict');
const { day, report, groups, csv, source, pct } = require('../insights.js');
const now = Date.parse('2026-12-19T17:00:00Z');
const D = 86400000;
assert.equal(day(now) - day(now - 1), 1);
const jobs = [
    { at: now, rule: 'Steel', submitted: 5, accepted: 4 },
    { at: now - 1, rule: 'Zinc', submitted: 8, accepted: 0 },
    { at: now - 6 * D, rule: 'Steel', submitted: 2, accepted: 2 },
    { at: now - 6 * D - 1, rule: 'Steel', submitted: 9, accepted: 0 },
    { at: now - 14 * D, rule: 'Steel', submitted: 99, accepted: 99 },
    { at: now + 1, rule: 'Steel', submitted: 100, accepted: 100 },
];
const r = report(jobs, now, 7);
assert.deepEqual(r.current, { jobs: 3, submitted: 15, accepted: 6 });
assert.equal(r.previous.submitted, 9);
assert.equal(pct(6, 15), '40%');
assert.equal(pct(0, 0), '—');
assert.equal(report(jobs, now, 7, 'Steel').current.submitted, 7);
assert.equal(csv(r.rows).trim().split('\r\n').length, 8);
assert(csv(r.rows).includes('2026-12-20,1,5,4'));
for (const days of [7, 30, 90]) {
    const x = report(jobs, now, days);
    for (const width of [10, 30])
        assert.equal(
            groups(x.rows, width).reduce((sum, v) => sum + v.submitted, 0),
            x.current.submitted,
        );
}
const raw = { created: '2026-12-19T17:00:00Z', counts: { total: 9, verified: 3 }, name: '=hidden' };
const demo = source(
    { jobs: ['Settled', 'Cancelled', 'Needs review'].map((status) => ({ ...raw, status })), rules: [] },
    true,
);
assert.equal(demo.jobs.length, 2);
assert.equal(report(demo.jobs, now, 7).current.accepted, 3);
assert(!csv(report(demo.jobs, now, 7).rows).includes('hidden'));
const real = source({
    items: [
        { kind: 'job', state: 'Accepted', created: now / 1000, rows: [{}, {}] },
        { kind: 'task', state: 'Open' },
    ],
});
assert.equal(real.tasks, 1);
assert.equal(report(real.jobs, now, 30).current.accepted, 2);
console.log('PASS: Jakarta boundaries, prior period, acceptance, filters, charts and safe daily export');

const { ruleStats } = require('../insights.js');
assert.deepEqual(
    ruleStats([
        { rule: 'A', submitted: 50, accepted: 50 },
        { rule: 'B', submitted: 2, accepted: 0, waiting: true },
        { rule: 'B', submitted: 3, accepted: 3 },
    ])[0],
    { name: 'B', submitted: 5, accepted: 3, pending: 1 },
);
