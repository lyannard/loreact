(function (root) {
    'use strict';
    const { esc, metric } = root.LoreactInsights;
    const categories = [
        'Account access',
        'Invitations',
        'Document import',
        'Rule review',
        'Task assignment',
        'Data privacy',
    ];
    const outcomes = ['Issue corrected', 'No fault found', 'Duplicate request', 'Guidance provided'];
    const filters = ['Active', 'Mine', 'Open', 'In review', 'Escalated', 'Resolved', 'All'];
    const options = (items, value) =>
        items.map((x) => `<option ${x === value ? 'selected' : ''}>${esc(x)}</option>`).join('');
    const date = (seconds) =>
        new Date(seconds * 1000).toLocaleString('en-GB', {
            timeZone: 'Asia/Jakarta',
            day: 'numeric',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        }) + ' WIB';
    const button = (name, label, style = '') =>
        `<button type="button" data-op="${name}" class="${style}">${esc(label)}</button>`;

    function mount(el, adapter) {
        let staff = adapter.staff,
            state = 'Active',
            page = 1,
            query = '',
            snapshot,
            busy = false,
            expiry;
        const local = adapter.local;
        const banner = () =>
            local
                ? `<div class="lr-line lr-scope"><span>${staff ? 'Demo staff console' : 'Demo support'} · This workspace only</span>
        ${button('switch', staff ? 'Back to requests' : 'Preview staff console')}</div>`
                : '';
        const active = () => el.isConnected;
        function shell(html) {
            el.innerHTML = banner() + '<p role="alert" class="lr-error"></p>' + html;
        }
        function locked() {
            clearTimeout(expiry);
            snapshot = null;
            adapter.clearCases?.();
            shell(`<form class="lr-box lr-unlock" data-form="unlock" method="post">
            <h2>Verify staff access</h2>
            <p class="lr-note">Confirm your password to review cases. Access ends after ten minutes or when your session expires.</p>
            <label>Current password<input name="password" autocomplete="current-password" type="password" required maxlength="128"></label>
            <button type="submit" class="lr-primary">Unlock console</button></form>`);
        }
        function row(t) {
            const old = snapshot.serverTime - t.created >= 86400 && t.state !== 'Resolved';
            const action =
                t.state === 'Resolved'
                    ? button('reopen', 'Reopen')
                    : t.state === 'In review'
                      ? t.mine
                          ? button('release', 'Release') +
                            button('escalate', 'Escalate') +
                            button('resolve', 'Resolve', 'lr-primary')
                          : snapshot.serverTime - t.updated >= 86400
                            ? button('claim', 'Reassign to me')
                            : 'Assigned to another operator'
                      : button('claim', 'Claim');
            return `<div class="lr-case" data-ticket="${esc(t.id)}">
            <div><b>${esc(t.category)}</b><small>Opened ${date(t.created)}${old ? ' · Over 24h' : ''}</small>
            <details><summary>Reference · ${esc(t.id.slice(0, 8))}</summary>
            <small>Request ID</small><code>${esc(t.id)}</code>
            ${staff ? '<small>Organization ID</small><code>' + esc(t.org) + '</code>' : ''}
            <small>Updated ${date(t.updated)}</small></details></div>
            <div><span class="lr-badge">${esc(t.state)}</span>${t.outcome ? '<small>' + esc(t.outcome) + '</small>' : ''}</div>
            ${staff ? '<div class="lr-controls">' + (t.restricted ? 'Requires independent review' : action) + '</div>' : ''}
            <div class="lr-confirm"></div></div>`;
        }
        function draw() {
            const s = snapshot.stats;
            const tools = staff
                ? `<form class="lr-toolbar" data-form="filter">
            <select name="state" aria-label="Case status">${options(filters, state)}</select>
            <input name="reference" value="${esc(query)}" placeholder="Request or organization ID" aria-label="Request or organization ID prefix" maxlength="36" pattern="[a-fA-F0-9\\-]*">
            <button type="submit">Search</button>${query || state !== 'Active' ? button('reset', 'Reset') : ''}</form>`
                : '';
            const head = staff
                ? `<div class="lr-between"><p class="lr-note">${local ? 'Updated ' + date(snapshot.serverTime) : 'Staff access until ' + date(snapshot.until)}</p>
            <div class="lr-controls">${button('refresh', 'Refresh')}${local ? '' : button('lock', 'Lock console')}</div></div>
            <div class="lr-box lr-metrics">
                ${metric('Active cases', s.active, 'Unresolved')}
                ${metric('Over 24h', s.overdue, 'Since opening')}
                ${metric('Escalated', s.escalated, 'Awaiting pickup')}
                ${metric('Jobs', s.jobs, 'All time')}
            </div>`
                : `<form class="lr-box" data-form="new"><h2>Request a review</h2>
            <p class="lr-note">${local ? 'Choose a category to try the support workflow in this browser.' : 'Send the issue category and organization ID to Loreact support. Files, interviews and record contents stay private.'}</p>
            <div class="lr-toolbar"><select name="category" aria-label="Issue category" required><option value="">Choose an issue</option>${options(categories)}</select>
            <button type="submit" class="lr-primary">Submit request</button></div></form>`;
            const body = `<div class="lr-box"><div class="lr-between"><h2>${staff ? 'Case queue' : 'Organization requests'}</h2>${staff ? '' : button('refresh', 'Refresh')}</div>${tools}
            ${snapshot.cases.map(row).join('') || '<p class="lr-empty">' + (query || state !== 'Active' ? 'No requests match these filters.' : staff ? 'No active cases.' : 'No support requests yet.') + '</p>'}
            ${page > 1 || snapshot.more ? `<div class="lr-pager">${page > 1 ? button('prev', 'Previous') : ''}Page ${page}${snapshot.more ? button('next', 'Next') : ''}</div>` : ''}</div>`;
            const footer = staff
                ? `${local ? '' : `<div class="lr-box"><h2>Platform totals</h2><div class="lr-line">Organizations <b>${s.organizations}</b></div><div class="lr-line">Registered profiles <b>${s.accounts}</b></div><div class="lr-line">Unexpired sessions <b>${s.sessions}</b></div><div class="lr-line">Deletion requests on file <b>${s.deletions}</b></div><p class="lr-note">Account deletion follows the separate privacy review process.</p></div>`}
            <div class="lr-box"><h2>Recent activity</h2>
            ${snapshot.history.map((h) => `<div class="lr-line"><div><b>${esc(h.action)}</b><small>${esc(h.who)}${h.ticket ? ' · ' + esc(h.ticket.slice(0, 8)) : ''}</small></div><small>${date(h.created)}</small></div>`).join('') || '<p class="lr-note">No changes yet.</p>'}</div>`
                : '';
            shell(head + (adapter.resultCases ? '<div id="resultCases"></div>' : '') + body + footer);
            adapter.resultCases?.();
        }

        async function read() {
            if (!active()) return;
            const result = await adapter.list({ staff, page, state, reference: query });
            if (!active()) return;
            snapshot = result;
            if (page > 1 && !snapshot.cases.length) {
                page--;
                return read();
            }
            clearTimeout(expiry);
            if (staff && !local)
                expiry = setTimeout(
                    () => {
                        if (active()) locked();
                    },
                    Math.max(0, result.until - result.serverTime) * 1000,
                );
            draw();
        }
        async function run(fn) {
            if (busy) return;
            busy = true;
            el.setAttribute('aria-busy', 'true');
            const alert = el.querySelector('.lr-error');
            if (alert) alert.textContent = '';
            try {
                await fn();
            } catch (error) {
                if (!active()) return;
                if (error.code === 'staff_locked') {
                    locked();
                    return;
                }
                if (error.status === 403 && staff && !local) locked();
                else if (!snapshot && !el.querySelector('form')) shell(button('refresh', 'Try again'));
                const feedback = el.querySelector('.lr-error');
                if (feedback) {
                    feedback.textContent = error.message || 'Request failed. Refresh to try again.';
                    feedback.scrollIntoView({ block: 'nearest' });
                }
            } finally {
                busy = false;
                el.removeAttribute('aria-busy');
            }
        }
        el.onsubmit = (e) => {
            e.preventDefault();
            const form = e.target;
            const fields = Object.fromEntries(new FormData(form));
            const id = form.closest('[data-ticket]')?.dataset.ticket;
            run(async () => {
                if (form.dataset.form === 'unlock') {
                    form.reset();
                    await adapter.unlock(fields.password);
                } else if (form.dataset.form === 'filter') {
                    state = fields.state;
                    query = fields.reference.trim().toLowerCase();
                    page = 1;
                } else if (form.dataset.form === 'new') {
                    await adapter.submit(fields.category);
                    page = 1;
                } else if (form.dataset.form === 'transition') {
                    const t = snapshot.cases.find((x) => x.id === id);
                    await adapter.update(id, { action: form.dataset.action, version: t.version, ...fields });
                }
                await read();
            });
        };
        el.onclick = (e) => {
            const b = e.target.closest('[data-op]');
            if (!b) return;
            const action = b.dataset.op;
            run(async () => {
                if (action === 'lock') {
                    locked();
                    await adapter.lock();
                    return;
                }
                if (action === 'switch') {
                    staff = !staff;
                    state = 'Active';
                    query = '';
                    page = 1;
                } else if (action === 'next') page++;
                else if (action === 'prev') page--;
                else if (action === 'reset') {
                    state = 'Active';
                    query = '';
                    page = 1;
                } else if (action !== 'refresh') {
                    const target = b.closest('[data-ticket]');
                    const confirm = target.querySelector('.lr-confirm');
                    if (action === 'cancel') {
                        confirm.replaceChildren();
                        return;
                    }
                    const prompts = {
                        resolve: 'Choose the outcome the organization will see.',
                        claim: 'Take responsibility for this request?',
                        release: 'Return this case to the open queue?',
                        escalate: 'Send this case to the escalation queue?',
                        reopen: 'Return this resolved case to the open queue?',
                    };
                    confirm.innerHTML = `<form data-form="transition" data-action="${action}"><p>${prompts[action]}</p>
                    ${action === 'resolve' ? '<select name="outcome" aria-label="Outcome" required><option value="">Choose outcome</option>' + options(outcomes) + '</select>' : ''}
                    <div class="lr-controls">${button('cancel', 'Cancel')}<button type="submit" class="lr-primary">Confirm ${esc(action)}</button></div></form>`;
                    confirm.querySelector('select,button').focus();
                    return;
                }
                await read();
            });
        };
        shell('<p role="status">Loading requests…</p>');
        run(read);
    }
    root.LoreactOperations = { mount };
})(window);
