'use strict';

const ResultDesk = (() => {
    const path = () => base + '/' + org.id + '/results';
    const ops = '/operations/result-cases';
    const money = (n) => 'Rp' + n.toLocaleString('id-ID');
    const short = (id) => id.slice(0, 8);
    const slot = (accepted = false) =>
        section(
            accepted ? 'Accepted jobs' : 'Job results',
            '<div id="resultDesk" data-accepted="' + accepted + '" aria-live="polite">Loading…</div>',
        );
    const check = (copy) =>
        '<label class="check"><input type="checkbox" name="confirmed" required>' + esc(copy) + '</label>';
    const reason = (label) =>
        '<label>' +
        esc(label) +
        '<textarea name="reason" required minlength="5" maxlength="800"></textarea></label>';
    const pager = (offset, more, action) =>
        offset || more
            ? '<div class="actions">' +
              (offset ? btn(action, 'Previous', offset - 20) : '') +
              (more ? btn(action, 'Next', offset + 20) : '') +
              '</div>'
            : '';
    let active;
    async function list(offset = 0) {
        const host = $('resultDesk');
        if (!host) return;
        const accepted = host.dataset.accepted === 'true';
        try {
            const d = await api(path() + '?offset=' + offset + '&accepted=' + accepted);
            if (!host.isConnected) return;
            host.innerHTML =
                (d.items
                    .map((r) =>
                        row(
                            'Job ' + short(r.job) + ' · Version ' + r.version,
                            r.eligible + ' eligible · ' + time(r.created),
                            tag(r.state) +
                                (r.state === 'Expired'
                                    ? ''
                                    : r.pending
                                      ? btn('r-job', 'View tasks', r.job)
                                      : btn('z-open', r.accepted ? 'View delivery' : 'Review result', r.job)),
                        ),
                    )
                    .join('') ||
                    '<p>' +
                        (accepted
                            ? 'No accepted jobs yet.'
                            : 'Complete a job in Jobs to review its results here.') +
                        '</p>') + pager(offset, d.more, 'z-page');
        } catch {
            if (host.isConnected)
                host.innerHTML = row(
                    'Results unavailable',
                    'Check your connection.',
                    btn('z-page', 'Retry', offset),
                );
        }
    }
    function target(d) {
        return { job: d.manifest.job, version: d.manifest.version, digest: d.digest };
    }
    function sample(r) {
        return (
            '<details><summary>' +
            esc('Row ' + r.row + ' · ' + r.values.sku + ' · ' + r.values.name) +
            '</summary>' +
            Object.entries(r.values)
                .map(([name, value]) => row(name === 'unitCost' ? 'Unit cost' : name, value))
                .join('') +
            row(
                'Source',
                r.evidence.sheet +
                    ' · ' +
                    Object.entries(r.evidence.location)
                        .map(([k, v]) => k + ' ' + v)
                        .join(' · '),
            ) +
            (Object.keys(r.evidence.corrections).length
                ? row('Reviewed fields', Object.keys(r.evidence.corrections).join(', '))
                : '') +
            '</details>'
        );
    }
    async function open(id) {
        const d = await api(path() + '/' + encodeURIComponent(id));
        active = d;
        const m = d.manifest,
            c = m.counts,
            receipt = d.receipt;
        let body =
            '<div class="result-panel">' +
            row(
                'Job ' + short(id) + ' · Version ' + m.version,
                receipt ? 'Accepted ' + time(receipt.accepted) : 'Review by ' + time(d.deadline),
                tag(m.pilot ? 'Free pilot' : 'IDR'),
            ) +
            '<dl class="result-counts">' +
            [
                ['Total', m.total],
                ['Eligible', c.passed],
                ['Unresolved', c.unresolved],
                ['Excluded', c.excluded],
            ]
                .map(([k, v]) => '<div><dt>' + k + '</dt><dd>' + v + '</dd></div>')
                .join('') +
            '</dl>' +
            row(
                (receipt ? 'Accepted amount ' : 'Total to approve ') + money(m.amount),
                c.passed + ' × ' + money(m.rate) + ' per eligible row',
            ) +
            (m.pilot
                ? '<p>No payment will be collected.</p>'
                : row(receipt ? 'Released' : 'To be released', money(m.maximum - m.amount))) +
            '<details><summary>Version and evidence</summary>' +
            row('Result digest', d.digest) +
            row('Rule revision ' + m.revision, m.rule) +
            row('Mapping ' + m.mapping, m.mappingHash) +
            row('Source digest', m.source) +
            (m.reference
                ? row('Reference digest', m.reference.sourceHash) +
                  row('Reference mapping ' + m.reference.mapping, m.reference.mappingHash)
                : '') +
            row('Measurements and prices', 'Dimensions in mm · IDR per pack · Unit cost in IDR') +
            row('Terms', m.terms + ' · ' + m.retentionDays + ' days of access after acceptance') +
            '</details>';
        if (d.case)
            body += row(
                d.case.decision ? 'Dispute decision · ' + d.case.decision : 'Dispute under review',
                [d.case.evidence, d.case.reason, d.paused ? 'Acceptance and downloads are paused.' : '']
                    .filter(Boolean)
                    .join(' '),
            );
        if (d.revoked) body += '<p>Download access has been revoked.</p>';
        if (!receipt) {
            body +=
                '<h3>Fixed preview</h3><p>' +
                esc(
                    d.sample.length
                        ? 'Showing ' + d.sample.length + ' of ' + c.passed + ' eligible rows.'
                        : 'No sample is available for this version.',
                ) +
                '</p>' +
                d.sample.map(sample).join('');
            if (!d.finance) body += '<p>Only a finance approver can accept this result.</p>';
        } else {
            body += row(
                m.pilot ? 'Pilot access' : 'Settlement reference',
                receipt.id + ' · Access ends ' + time(receipt.expires),
            );
            if (d.export) {
                body +=
                    '<h3>Download eligible records</h3><div class="result-formats">' +
                    ['csv', 'xlsx', 'json'].map((fmt) => btn('z-file', fmt.toUpperCase(), fmt)).join('') +
                    '</div><p role="status" id="resultStatus"></p>';
            } else if (!d.paused && !d.revoked) body += '<p>Ask the owner for export permission.</p>';
        }
        const controls = [];
        if (!d.paused && !d.revoked) {
            if (!receipt && d.finance) controls.push(btn('z-reject', 'Reject result', id));
            if (d.finance || manager()) controls.push(btn('z-dispute', 'Open dispute', id));
            if (receipt && d.owner) controls.push(btn('z-revoke', 'Revoke access', id));
        }
        if (controls.length) body += '<div class="actions">' + controls.join('') + '</div>';
        const approve = !receipt && d.finance && !d.paused && !d.revoked;
        if (approve)
            body += check(
                'I accept all ' +
                    c.passed +
                    ' eligible rows in version ' +
                    m.version +
                    ' for ' +
                    money(m.amount) +
                    '.',
            );
        body += '</div>';
        ask(
            receipt ? 'Accepted delivery' : 'Review result',
            body,
            approve ? (m.pilot ? 'Accept free pilot' : 'Accept and settle') : '',
            async () => {
                await api(path(), {
                    ...target(d),
                    action: 'accept',
                    confirmed: true,
                    pilot: m.pilot,
                    amount: m.amount,
                });
                await load('Results');
                await open(id);
            },
        );
    }
    async function download(fmt) {
        const d = active;
        const host = $('resultStatus');
        host.textContent = 'Preparing ' + fmt.toUpperCase() + '…';
        try {
            const grant = await api(path(), { ...target(d), action: 'grant', format: fmt });
            const r = await fetch('/api/v1' + path() + '/download', {
                method: 'POST',
                credentials: 'same-origin',
                cache: 'no-store',
                headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
                body: JSON.stringify({ ticket: grant.id }),
            });
            if (!r.ok) throw Error((await r.json()).message || 'Download unavailable.');
            const url = URL.createObjectURL(await r.blob());
            const a = document.createElement('a');
            a.href = url;
            a.download = 'Loreact-' + short(d.manifest.job) + '-v' + d.manifest.version + '.' + fmt;
            document.body.append(a);
            a.click();
            a.remove();
            setTimeout(() => URL.revokeObjectURL(url), 60000);
            host.textContent = 'File sent to your browser.';
        } catch (error) {
            host.textContent = 'You can retry without another charge.';
            throw error;
        }
    }
    function decide(action) {
        const d = active;
        const title = { reject: 'Reject result', dispute: 'Open dispute', revoke: 'Revoke access' }[action];
        const copy = {
            reject: 'This closes the job and releases any remaining hold.',
            dispute:
                'Describe the row, field and source evidence. Access pauses during independent review. The original deadline still applies.',
            revoke: 'Future downloads will stop. Already downloaded files cannot be recalled.',
        }[action];
        ask(
            title,
            '<div class="result-panel">' +
                row('Job ' + short(d.manifest.job) + ' · Version ' + d.manifest.version, copy) +
                (action === 'revoke'
                    ? check('I understand this is permanent.')
                    : reason('Reason and supporting evidence')) +
                '</div>',
            title,
            async (v) => {
                await api(path(), {
                    ...target(d),
                    action,
                    ...(action === 'revoke' ? { confirmed: true } : { evidence: v.reason }),
                });
                await load('Results');
                pop.close();
                tell(action === 'dispute' ? 'Dispute sent for independent review.' : 'Result updated.');
            },
        );
    }
    let cases = [];
    async function staffList(offset = 0) {
        const host = $('resultCases');
        if (!host) return;
        try {
            const d = await api(ops + '?offset=' + offset);
            if (!host.isConnected) return;
            cases = d.items;
            host.innerHTML =
                section(
                    'Delivery disputes',
                    cases
                        .map((t) =>
                            row(
                                'Job ' + short(t.job) + ' · Version ' + t.version,
                                (t.delivered ? 'After delivery' : 'Before acceptance') +
                                    ' · ' +
                                    time(t.created),
                                btn('z-resolve', 'Review case', t.id),
                            ),
                        )
                        .join('') || '<p>No pending delivery disputes.</p>',
                ) + pager(offset, d.more, 'z-staff');
        } catch {
            if (host.isConnected) host.innerHTML = btn('z-staff', 'Retry delivery disputes', '0');
        }
    }
    function adjudicate(id) {
        const t = cases.find((x) => x.id === id);
        const choices = t.delivered
            ? t.pilot
                ? ['Dismiss', 'Revoke']
                : ['Dismiss', 'Refund', 'Revoke']
            : ['Dismiss', 'Correct', 'Reject'];
        ask(
            'Review dispute',
            '<div class="result-panel" id="resultCaseForm">' +
                row('Job ' + short(t.job) + ' · Version ' + t.version, t.evidence) +
                select(
                    'decision',
                    'Decision',
                    [['', 'Choose a decision'], ...choices.map((v) => [v, v])],
                    '',
                ) +
                '<div id="correctFields" hidden><label>Source row<input type="number" min="1" max="200" name="row"></label>' +
                select(
                    'field',
                    'Mapped field',
                    [
                        'sku',
                        'name',
                        'category',
                        'material',
                        'diameter',
                        'length',
                        'pitch',
                        'pack',
                        'cost',
                    ].map((v) => [v, v]),
                    'sku',
                    false,
                ) +
                '</div>' +
                reason('Evidence and reasoning') +
                check('I reviewed this case independently.') +
                '</div>',
            'Record decision',
            async (v) => {
                await api(ops, {
                    id,
                    action: v.decision,
                    reason: v.reason,
                    ...(v.decision === 'Correct' ? { row: Number(v.row), field: v.field } : {}),
                });
                pop.close();
                await staffList();
            },
        );
        pop.querySelector('[name=decision]').onchange = (e) => {
            $('correctFields').hidden = e.target.value !== 'Correct';
            pop.querySelector('[name=row]').required = !$('correctFields').hidden;
        };
    }
    function act(name, id) {
        if (name === 'z-page') return list(Number(id));
        if (name === 'z-open') return open(id);
        if (name === 'z-file') return download(id);
        if (name === 'z-staff') return staffList(Number(id));
        if (name === 'z-resolve') return adjudicate(id);
        return decide(name.slice(2));
    }
    return { slot, list, act, staffList };
})();
