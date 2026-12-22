'use strict';

const ReviewDesk = (() => {
    const path = () => base + '/' + org.id + '/reviews';
    const sound = LoreactChimes.create();
    const last = new Map();
    let timer,
        generation = 0;
    const slot = (kind) =>
        section(
            kind === 'tasks' ? 'Job reviews' : 'Review notifications',
            '<div id="reviewDesk" data-kind="' + kind + '" aria-live="polite">Loading…</div>',
        );
    const fieldNames = {
        sku: 'SKU',
        name: 'Item name',
        stock: 'Digital stock',
        cost: 'Price per pack',
        pack: 'Units per pack',
    };
    const field = (k) => fieldNames[k] || k[0].toUpperCase() + k.slice(1);
    const pairs = (o) =>
        Object.entries(o || {})
            .map(([k, v]) => field(k) + ' ' + v)
            .join(' · ');
    function badge(unread) {
        const tab = document.querySelector('nav [data-id="Notifications"]');
        if (!tab) return;
        const key = profile.id + '/' + org.id;
        if (last.has(key) && unread > last.get(key)) {
            sound.configure({ notices: org.personal?.notices !== false });
            sound.play('notice');
        }
        last.set(key, unread);
        let span = tab.querySelector('span');
        if (!span) {
            span = document.createElement('span');
            span.setAttribute('aria-live', 'polite');
            tab.append(span);
        }
        span.textContent = unread ? ' (' + unread + ')' : '';
    }
    function task(t) {
        const closed = ['Closed', 'Cancelled'].includes(t.state);
        return row(
            'Row ' + t.row + ' · Job ' + t.job.slice(0, 8),
            [label(t.assignee), closed ? time(t.updated) : 'Due ' + time(t.due)].join(' · '),
            tag(!closed && t.escalated ? 'Overdue' : t.state) +
                (!t.available ? '' : btn('r-open', 'View task', t.id)),
        );
    }
    function notice(n) {
        return row(
            n.event,
            time(n.created),
            (n.seen ? '' : btn('r-read', 'Mark read', n.id)) +
                (n.available ? btn('r-alert', 'View task', n.id + '/' + n.task) : ''),
        );
    }
    async function mount(offset = 0, job = '') {
        clearTimeout(timer);
        const request = ++generation;
        if (!org) return;
        const host = $('reviewDesk');
        const tab = document.querySelector('nav [data-id="Notifications"]');
        const kind = host?.dataset.kind || 'badge';
        const current = () => request === generation && tab?.isConnected && (!host || host.isConnected);
        try {
            const d = await api(
                path() +
                    '?kind=' +
                    kind +
                    '&offset=' +
                    offset +
                    (job ? '&job=' + encodeURIComponent(job) : ''),
            );
            if (!current()) return;
            badge(d.unread);
            if (host) {
                const tasks = kind === 'tasks';
                let html = job
                    ? row('Job ' + job.slice(0, 8), 'Filtered reviews', btn('r-page', 'All jobs', '0'))
                    : '';
                html +=
                    d.items.map(tasks ? task : notice).join('') ||
                    (tasks ? '<p>No job reviews assigned.</p>' : '<p>No review notifications.</p>');
                if (offset || d.more)
                    html +=
                        '<div class="actions">' +
                        (offset ? btn('r-page', 'Previous', offset - 20 + '/' + job) : '') +
                        (d.more ? btn('r-page', 'Next', offset + 20 + '/' + job) : '') +
                        '</div>';
                if (host.innerHTML !== html) host.innerHTML = html;
            }
        } catch {
            if (host && current())
                host.innerHTML = row(
                    'Could not load reviews',
                    'Check your connection.',
                    btn('r-page', 'Retry', offset + '/' + job),
                );
        } finally {
            if (current()) {
                const refresh = () => {
                    if (!current()) return;
                    if (document.hidden || busy || pop.open) timer = setTimeout(refresh, 15000);
                    else mount(offset, job);
                };
                timer = setTimeout(refresh, 20000);
            }
        }
    }
    function summary(d) {
        const history = d.history
            .slice()
            .reverse()
            .map((h) =>
                row(
                    label(h.actor) + ' · ' + h.action + ' · ' + time(h.at),
                    [
                        h.evidence,
                        pairs(h.changes),
                        h.physical != null ? 'Physical count ' + h.physical : '',
                        h.distinct ? 'Distinct item' : '',
                    ]
                        .filter(Boolean)
                        .join(' · '),
                ),
            )
            .join('');
        return (
            '<div class="k-record">' +
            row('Row ' + d.row + ' · ' + d.status, d.issues.join(' · ') || 'Review complete') +
            row('Source', d.sheet + ' · ' + pairs(d.ref) + ' · ' + d.unit) +
            Object.entries(d.values)
                .map(([k, v]) => row(field(k), v || 'Missing'))
                .join('') +
            (d.reference ? row('Reference', pairs(d.reference) + ' · ' + pairs(d.referenceRef)) : '') +
            (d.matches.length ? row('Check against', d.matches.join(', ')) : '') +
            (d.digital != null
                ? row(
                      'Stock in units',
                      'Digital ' + (d.digital || 'unknown') + ' · Physical ' + (d.physical ?? 'unconfirmed'),
                  )
                : '') +
            (Object.keys(d.edits).length ? row('Corrections', pairs(d.edits)) : '') +
            row(label(d.assignee) + ' · ' + d.state, 'Due ' + time(d.due)) +
            (history ? '<details open><summary>Evidence history</summary>' + history + '</details>' : '') +
            '</div>'
        );
    }
    const target = (d) => ({ id: d.id, version: d.version, resultVersion: d.resultVersion });
    async function save(d, action, body) {
        await api(path(), { action, ...target(d), ...body });
        await load('Tasks');
        pop.close();
        tell(
            action === 'submit'
                ? 'Evidence sent for review.'
                : 'Review updated. Check Jobs for the latest counts.',
        );
    }
    function assign(d) {
        const iso = new Date(d.due * 1000);
        const local = new Date(iso.getTime() - iso.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
        ask(
            'Assign review',
            select(
                'user',
                'Team member',
                org.members.map((m) => [m.id, m.name]),
                d.assignee,
            ) +
                input('due', 'Due in your local time', local, 'type="datetime-local"') +
                '<p>Choose a time before ' +
                esc(time(d.deadline)) +
                '. Overdue reviews also notify the owner.</p>',
            'Save assignment',
            (v) => save(d, 'assign', { user: v.user, due: Math.floor(new Date(v.due).getTime() / 1000) }),
        );
    }
    function edit(d, action) {
        const correct = ['submit', 'resolve'].includes(action);
        const titles = {
            submit: 'Submit evidence',
            resolve: 'Recheck record',
            reopen: 'Reopen review',
            exclude: 'Exclude record',
            unresolved: 'Close unresolved',
        };
        let html = summary(d);
        if (correct) {
            html +=
                '<p>Enter only verified corrections. Use ' +
                esc(d.unit) +
                ' for dimensions and IDR per pack for prices.</p>';
            for (const k of Object.keys(d.values)) {
                html +=
                    '<label>' +
                    esc(field(k)) +
                    ' correction<input name="change-' +
                    k +
                    '" maxlength="200" placeholder="' +
                    esc(d.edits[k] || d.values[k] || 'Missing') +
                    '"></label>';
            }
            if (d.digital)
                html +=
                    '<label>Physical count in units<input name="count" type="number" step="1" min="0" max="999999999999"></label><p>Record a person’s count and identify the counter, location and time below.</p>';
            if (d.issues.includes('Possible match'))
                html +=
                    '<label class="check"><input type="checkbox" name="distinct">I verified that this is a different item. Confirm separately from edits.</label>';
        } else
            html +=
                '<p>' +
                (action === 'reopen'
                    ? 'Reset this decision and rerun matching. The history stays available.'
                    : 'This record will be ineligible. If no eligible records or open reviews remain, the job ends and any hold is released.') +
                '</p>';
        html +=
            note('evidence', 'Evidence and reason') +
            '<label class="check"><input type="checkbox" name="confirmed" required>I checked the source and confirm this decision.</label>';
        ask(titles[action], html, titles[action], (v) => {
            const body = { confirmed: true, evidence: v.evidence };
            if (correct) {
                body.changes = Object.fromEntries(
                    Object.entries(v)
                        .filter(([k, x]) => k.startsWith('change-') && x.trim())
                        .map(([k, x]) => [k.slice(7), x.trim()]),
                );
                body.distinct = !!v.distinct;
                if (v.count) body.physical = Number(v.count);
            }
            return save(d, action, body);
        });
    }
    async function open(id) {
        const d = await api(path() + '/' + encodeURIComponent(id));
        let controls = '';
        if (d.state === 'Closed') {
            if (d.expert) controls = btn('r-reopen', 'Reopen review', id);
        } else {
            if (d.manager) controls += btn('r-assign', 'Assign', id);
            if (d.expert)
                controls +=
                    btn('r-resolve', 'Correct and recheck', id, 'solid') +
                    btn('r-exclude', 'Exclude', id) +
                    btn('r-unresolved', 'Close unresolved', id);
            else if (d.state === 'Open') controls += btn('r-submit', 'Submit evidence', id, 'solid');
        }
        ask('Job review', summary(d) + '<div class="actions">' + controls + '</div>');
        // Use the version the reviewer actually saw, even if another tab has since changed it.
        for (const button of pop.querySelectorAll('[data-do^="r-"]')) {
            button.onclick = (e) => {
                e.stopPropagation();
                if (!busy) {
                    const a = button.dataset.do.slice(2);
                    if (a === 'assign') assign(d);
                    else edit(d, a);
                }
            };
        }
    }
    async function act(action, id) {
        const [first, second] = id.split('/');
        if (action === 'r-page') return mount(Number(first), second || '');
        if (action === 'r-job') {
            pop.close();
            render('Tasks');
            return mount(0, id);
        }
        if (action === 'r-open') return open(id);
        if (action === 'r-read' || action === 'r-alert') {
            await api(path(), { action: 'read', id: first });
            await mount();
            if (second) await open(second);
        }
    }
    return { slot, mount, act };
})();
