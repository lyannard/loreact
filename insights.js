/* Same reporting definitions for both clients. Only the local adapter reads demo data. */
(function (root) {
    'use strict';
    const DAY = 86400000;
    const day = (ms) => Math.floor((ms + 7 * 3600000) / DAY);
    const iso = (d) => new Date(d * DAY).toISOString().slice(0, 10);
    const fmt = (d) =>
        new Date(d * DAY).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
    const num = (n) => n.toLocaleString('en-US');
    const amount = (n, unit) => num(n) + ' ' + unit + (n === 1 ? '' : 's');
    const esc = (v) =>
        String(v ?? '').replace(
            /[&<>"']/g,
            (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', "'": '&#39;', '"': '&quot;' })[c],
        );
    const pct = (a, b) =>
        b ? ((100 * a) / b).toLocaleString('en-US', { maximumFractionDigits: 1 }) + '%' : '—';

    function source(snapshot, local = false) {
        if (local) {
            return {
                jobs: snapshot.jobs
                    .filter((j) => j.status !== 'Cancelled')
                    .map((j) => ({
                        id: j.id,
                        name: j.name,
                        rule: j.rule?.name || 'Unlinked',
                        at: Date.parse(j.created),
                        submitted: j.counts.total,
                        accepted: j.status === 'Settled' ? j.counts.verified : 0,
                        state: j.status,
                        waiting: ['Needs review', 'Awaiting acceptance'].includes(j.status),
                    })),
                tasks: (snapshot.work?.tasks || []).filter(
                    (t) => !['Cancelled', 'Completed'].includes(t.status),
                ).length,
                drafts: snapshot.rules.filter((r) => r.status === 'Draft').length,
            };
        }
        const items = (kind) => snapshot.items.filter((t) => t.kind === kind);
        return {
            jobs: items('job').filter(j=>!['Cancelled','Superseded'].includes(j.state)).map((j) => ({
                id: j.id,
                name: j.title,
                rule: j.ruleTitle,
                at: j.created * 1000,
                submitted: j.total??j.rows.length,
                accepted: j.state === 'Accepted' ? (j.total??j.rows.length) : 0,
                state: j.state,
                waiting: j.state === 'Ready'||j.state==='Changes requested'||j.hold,
            })),
            tasks: items('task').filter((t) => t.state === 'Open').length,
            drafts: items('rule').filter((r) => r.state === 'Draft').length,
        };
    }

    function report(jobs, now, days, rule = '') {
        const last = day(now);
        const first = last - days + 1;
        const rows = Array.from({ length: days }, (_, i) => ({
            day: first + i,
            jobs: 0,
            submitted: 0,
            accepted: 0,
        }));
        const previous = { jobs: 0, submitted: 0, accepted: 0 };
        const current = { ...previous };
        const list = [];
        function add(row, j) {
            row.jobs++;
            row.submitted += j.submitted;
            row.accepted += j.accepted;
        }
        for (const j of jobs) {
            if (!Number.isFinite(j.at) || j.at > now || (rule && j.rule !== rule)) continue;
            const index = day(j.at) - first;
            if (index < 0) {
                if (index >= -days) add(previous, j);
                continue;
            }
            add(current, j);
            add(rows[index], j);
            list.push(j);
        }
        return { rows, current, previous, first, last, list: list.sort((a, b) => b.at - a.at) };
    }
    function csv(rows) {
        return (
            [
                'date_wib,jobs,submitted_records,accepted_records',
                ...rows.map((r) => [iso(r.day), r.jobs, r.submitted, r.accepted].join(',')),
            ].join('\r\n') + '\r\n'
        );
    }
    function button(key, text, value = '', cls = '') {
        return `<button type="button" data-insight="${key}" data-value="${esc(value)}" class="${cls}">${esc(text)}</button>`;
    }
    function metric(title, value, hint) {
        return `<div><span>${esc(title)}</span><strong>${esc(value)}</strong><small>${esc(hint)}</small></div>`;
    }
    function delta(value, prior) {
        if (!prior) return value ? 'None in prior period' : 'No change';
        const d = value - prior;
        return d ? (d > 0 ? '+' : '−') + num(Math.abs(d)) + ' vs prior period' : 'No change';
    }
    function groups(rows, limit) {
        const size = Math.ceil(rows.length / limit);
        const result = [];
        for (let i = 0; i < rows.length; i += size) {
            const batch = rows.slice(i, i + size);
            const start = batch[0].day,
                end = batch[batch.length - 1].day;
            const sum = (key) => batch.reduce((v, row) => v + row[key], 0);
            result.push({
                start,
                end,
                name: fmt(start) + (start === end ? '' : ' – ' + fmt(end)),
                submitted: sum('submitted'),
                accepted: sum('accepted'),
            });
        }
        return result;
    }

    function ruleStats(jobs) {
        const stats = new Map();
        for (const j of jobs) {
            const row = stats.get(j.rule) || { name: j.rule, submitted: 0, accepted: 0, pending: 0 };
            row.submitted += j.submitted;
            row.accepted += j.accepted;
            if (j.waiting) row.pending++;
            stats.set(j.rule, row);
        }
        return Array.from(stats.values()).sort((a, b) => b.pending - a.pending || b.submitted - a.submitted);
    }
    function breakdown(list) {
        const rows = ruleStats(list);
        if (rows.length < 2) return '';
        return `<div class="lr-box"><h2>Review workload by rule</h2>
        <p class="lr-note">Rules with the most jobs awaiting review appear first.</p>
        <div class="lr-scroll">${rows
            .map(
                (row) => `<div class="lr-line"><div><b>${esc(row.name)}</b>
        <small>${num(row.accepted)} of ${num(row.submitted)} records accepted · ${pct(row.accepted, row.submitted)}</small></div>
        <span>${num(row.pending)} awaiting review</span></div>`,
            )
            .join('')}</div></div>`;
    }

    function chart(points, selected) {
        const populated = points.filter((p) => p.submitted);
        if (populated.length === 1) {
            const p = populated[0];
            const i = points.indexOf(p);
            return `<button type="button" data-insight="bar" data-value="${i}" aria-pressed="${selected === i}" class="lr-single">
                <b>${p.name} · ${num(p.submitted)} submitted</b>
                <span><i style="width:${(100 * p.accepted) / p.submitted}%"></i></span>
                <small>${num(p.accepted)} accepted · ${num(p.submitted - p.accepted)} other submitted</small>
            </button>`;
        }
        const top = Math.max(...points.map((p) => p.submitted), 1);
        const bars = points
            .map((p, i) => {
                const tip =
                    p.name + ' · ' + num(p.submitted) + ' submitted · ' + num(p.accepted) + ' accepted';
                return `<button type="button" class="lr-bar" data-insight="bar" data-value="${i}"
            aria-label="${esc(tip)}" title="${esc(tip)}" aria-pressed="${i === selected}">
            <span style="height:${(100 * p.submitted) / top}%"><i style="height:${p.submitted ? (100 * p.accepted) / p.submitted : 0}%"></i></span></button>`;
            })
            .join('');
        return `<div class="lr-chart"><div class="lr-axis"><span>${num(top)}</span><span>0</span></div>
        <div class="lr-plot">${bars}</div></div>
        <div class="lr-dates"><span>${fmt(points[0].start)}</span><span>${fmt(points.at(-1).end)}</span></div>`;
    }
    function mount(el, options) {
        const { snapshot, local, open, now } = options;
        const data = source(snapshot, local);
        const rules = [...new Set(data.jobs.map((j) => j.rule))].sort();
        let days = 30,
            rule = '',
            selected = -1,
            page = 0;
        let r, points;
        const narrow = matchMedia('(max-width: 680px)');
        function draw() {
            r = report(data.jobs, now, days, rule);
            const { current: c, previous: p } = r;
            points = groups(r.rows, narrow.matches ? 10 : 30);
            const selectedGroup = points[selected];
            const list = selectedGroup
                ? r.list.filter((j) => day(j.at) >= selectedGroup.start && day(j.at) <= selectedGroup.end)
                : r.list;
            const waiting = data.jobs.filter((j) => j.waiting);
            const oldest = waiting.length ? Math.max(...waiting.map((j) => day(now) - day(j.at))) : 0;
            const ranges = [7, 30, 90]
                .map(
                    (n) =>
                        `<button type="button" data-insight="period" data-value="${n}" aria-pressed="${days === n}">${n} days</button>`,
                )
                .join('');
            const choices = rules
                .map((k) => `<option ${k === rule ? 'selected' : ''} value="${esc(k)}">${esc(k)}</option>`)
                .join('');
            const visible = list.slice(page * 8, page * 8 + 8);
            el.innerHTML = `<div class="lr-toolbar">
            <div class="lr-switch" role="group" aria-label="Reporting period">${ranges}</div>
            <select aria-label="Filter by rule name"><option value="">All rules</option>${choices}</select>
            ${button('csv', 'Export CSV')}
        </div>
        <div class="lr-filterline">${iso(r.first)} – ${iso(r.last)} · Jakarta time (WIB)</div>
        <div class="lr-box lr-metrics" aria-live="polite">
        ${metric('Jobs', num(c.jobs), delta(c.jobs, p.jobs))}
        ${metric('Records submitted', num(c.submitted), delta(c.submitted, p.submitted))}
        ${metric('Records accepted', num(c.accepted), delta(c.accepted, p.accepted))}
        ${metric('Acceptance rate', pct(c.accepted, c.submitted), 'Of submitted records')}</div>
        <div class="lr-box">
        <div class="lr-between"><h2>Record volume</h2><div class="lr-key"><span>Accepted</span><span>Other submitted</span></div></div>
        ${c.jobs ? chart(points, selected) : '<div class="lr-empty">No jobs in this period. Choose a different period or import a file.</div>'}
        <p class="lr-note">Grouped by submission date, using current outcomes. ${local ? 'Cancelled jobs are excluded. Accepted records are verified rows in settled jobs.' : 'Submitted totals include jobs awaiting acceptance.'}</p>
        </div>
        <div class="lr-box"><div class="lr-between"><h2>${selectedGroup ? selectedGroup.name + ' · ' + num(selectedGroup.accepted) + ' of ' + num(selectedGroup.submitted) + ' accepted' : 'Jobs in this period'}</h2>
        ${selectedGroup ? button('clear', 'Clear selection') : ''}</div>
        ${
            visible
                .map(
                    (
                        j,
                    ) => `<button type="button" class="lr-job" data-insight="job" data-value="${esc(j.id)}"><span><b>${esc(j.name)}</b><small>${fmt(day(j.at))} · ${esc(j.rule)}</small></span>
        <span>${amount(j.submitted, 'record')}</span><span>${esc(j.state)} ›</span></button>`,
                )
                .join('') || '<p class="lr-note">No jobs to show.</p>'
        }
        ${list.length > 8 ? `<div class="lr-pager">${page ? button('prev', 'Previous') : ''}<span>${page + 1} / ${Math.ceil(list.length / 8)}</span>${list.length > (page + 1) * 8 ? button('next', 'Next') : ''}</div>` : ''}</div>
        ${breakdown(list)}
        <div class="lr-box"><h2>Open work across the organization</h2><p class="lr-note">Current totals across all dates and rules.</p>
        ${[
            [
                'Jobs',
                amount(waiting.length, 'job') +
                    ' awaiting review' +
                    (oldest ? ' · Oldest submitted ' + amount(oldest, 'day') + ' ago' : ''),
            ],
            ['Tasks', amount(data.tasks, 'open task')],
            ['Rules', amount(data.drafts, 'draft rule')],
        ]
            .map(
                ([key, label]) =>
                    `<div class="lr-line">${esc(label)}${button('go', 'View ' + key.toLowerCase(), key)}</div>`,
            )
            .join('')}</div>
        <details><summary>How these numbers are calculated</summary><p class="lr-note">The selected period includes today so far. Changes compare the same number of preceding calendar days. Acceptance is accepted records divided by submitted records, including work still awaiting a decision. A dash means there were no submissions. Rule names group versions with the same name. The CSV contains daily totals for the selected period and rule.</p></details>`;
        }
        el.onchange = (e) => {
            if (!e.target.matches('select')) return;
            rule = e.target.value;
            page = 0;
            selected = -1;
            draw();
            el.querySelector('select').focus();
        };
        el.onclick = (e) => {
            const b = e.target.closest('[data-insight]');
            if (!b) return;
            const { insight: key, value } = b.dataset;
            if (key === 'job' || key === 'go') return open(key, value);
            if (key === 'csv') {
                const url = URL.createObjectURL(new Blob([csv(r.rows)], { type: 'text/csv;charset=utf-8' }));
                const link = document.createElement('a');
                link.href = url;
                link.download = 'Loreact-' + iso(r.first) + '-' + iso(r.last) + '.csv';
                link.click();
                setTimeout(() => URL.revokeObjectURL(url), 1000);
                return;
            }
            if (key === 'next' || key === 'prev') page += key === 'next' ? 1 : -1;
            else {
                page = 0;
                if (key === 'period') days = Number(value);
                selected = key === 'bar' && selected !== Number(value) ? Number(value) : -1;
            }
            draw();
            (
                el.querySelector(`[data-insight="${key}"][data-value="${value}"]`) ||
                el.querySelector('.lr-job') ||
                el.querySelector('[aria-pressed=true]')
            )?.focus({ preventScroll: true });
        };
        draw();
    }

    const api = { source, report, ruleStats, groups, csv, day, pct, mount, metric, esc, button };
    if (typeof module !== 'undefined') module.exports = api;
    else root.LoreactInsights = api;
})(typeof window === 'undefined' ? globalThis : window);
