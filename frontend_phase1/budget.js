'use strict';

const JobBudget = (() => {
    let timer;
    const path = () => base + '/' + org.id + '/budget';
    const money = (n) => 'Rp' + n.toLocaleString('id-ID');
    const slot = () =>
        section('Job quotes and reservations', '<div id="budgetDesk" aria-live="polite">Loading…</div>');
    const pending = (q) => ['Queued', 'Review'].includes(q.state);
    const cost = (q) => (q.pilot ? 'Zero-fee pilot' : money(q.maximum) + ' maximum');
    const state = (q) =>
        q.counts?.pending && q.state === 'Review'
            ? 'Needs review'
            : q.state === 'Queued' && q.progress
              ? q.progress.stage + ' · ' + q.progress.processed + '/' + q.count
              : q.state === 'No eligible'
                ? 'No eligible rows'
                : q.state;
    const ref = (q) => q.quote.slice(0, 8);
    const date = (q) =>
        q.state === 'Open'
            ? 'Expires ' + time(q.expires)
            : pending(q)
              ? 'Due ' + time(q.deadline)
              : time(q.finished || q.issued);
    function prompt(q, d) {
        if (q.state === 'Open') return d.budget ? 'Review quote' : 'View quote';
        if (q.state === 'Review') return 'Review counts';
        return 'Details';
    }
    async function list(offset = 0) {
        clearTimeout(timer);
        const host = $('budgetDesk');
        if (!host) return;
        try {
            const d = await api(path() + '?offset=' + offset);
            if (!host.isConnected) return;
            let html = d.enabled
                ? row(
                      'Approved documents',
                      'Request a quote before starting a job.',
                      primary('b-new', 'Request quote'),
                  )
                : '<p>New quotes are disabled for this organization.</p>';
            if (d.balance)
                html += row(
                    'Available ' + money(d.balance.available),
                    'Reserved ' + money(d.balance.reserved),
                    btn('b-page', 'Refresh', offset),
                );
            for (const q of d.items) {
                html += row(
                    state(q) + ' · ' + cost(q),
                    [ref(q), label(q.requester), q.count + ' rows', date(q)].join(' · '),
                    btn('b-open', prompt(q, d), q.quote),
                );
            }
            if (offset || d.more)
                html +=
                    '<div class="actions">' +
                    (offset ? btn('b-page', 'Previous', offset - 20) : '') +
                    (d.more ? btn('b-page', 'Next', offset + 20) : '') +
                    '</div>';
            if (host.innerHTML !== html) host.innerHTML = html;
            if (d.enabled || d.items.some(pending))
                timer = setTimeout(
                    () => {
                        if (host.isConnected) list(offset);
                    },
                    d.items.some((q) => q.state === 'Queued') ? 2000 : 30000,
                );
        } catch {
            if (host.isConnected)
                host.innerHTML = row(
                    'Unable to load quotes',
                    'Check your connection.',
                    btn('b-page', 'Retry', offset),
                );
        }
    }
    async function offer() {
        const { files, policies, last } = await api(path() + '/options');
        if (!files.length || !policies.length)
            return ask(
                'Request quote',
                '<p>Approve a document mapping in Documents and activate a tested rule in Rules first.</p>',
            );
        const previous = policies.find((p) => p.id === last?.policy);
        ask(
            'Request quote',
            select(
                'document',
                'Approved document',
                [
                    ['', 'Choose a file'],
                    ...files.map((f) => [
                        f.id,
                        f.name + ' · mapping ' + f.version + ' · ' + f.id.slice(0, 8),
                    ]),
                ],
                '',
            ) +
                select(
                    'policy',
                    'Active rule',
                    [
                        ['', 'Choose a rule'],
                        ...policies.map((p) => [p.id, p.title + ' · revision ' + p.revision]),
                    ],
                    previous?.id || '',
                ) +
                select(
                    'reference',
                    'Reference catalog or digital stock (optional)',
                    [
                        ['', 'No reference'],
                        ...files.map((f) => [
                            f.id,
                            f.name + ' · mapping ' + f.version + ' · ' + f.id.slice(0, 8),
                        ]),
                    ],
                    '',
                    false,
                ) +
                '<p>Use a separate approved file. A digital stock column requests a physical count for each item.</p>' +
                (previous
                    ? '<p>Your last reviewed rule in this organization is selected. Check that it fits this file.</p>'
                    : '') +
                '<p>This request does not start work or reserve credit.</p>',
            'Get quote',
            async (v) => {
                const p = policies.find((p) => p.id === v.policy);
                const r = await api(path(), {
                    action: 'quote',
                    ...v,
                    reference: v.reference
                        ? { document: v.reference, version: files.find((f) => f.id === v.reference).version }
                        : null,
                    mapping: files.find((f) => f.id === v.document).version,
                    ruleDigest: p.digest,
                });
                await load();
                await show(r.quote);
            },
        );
    }
    async function decide(q, action) {
        await api(path(), {
            action,
            quote: q.quote,
            digest: q.digest,
            confirmed: true,
            pilotTerms: action === 'submit' && q.pilot,
        });
        await load();
        pop.close();
        tell(
            {
                submit: 'Job submitted. Check progress in Jobs.',
                withdraw: 'Quote withdrawn.',
                cancel: 'Job cancelled. Any reserved credit has been released.',
            }[action],
        );
    }
    async function show(id, action) {
        const d = await api(path() + '?quote=' + encodeURIComponent(id));
        const q = d.items[0];
        if (action)
            return ask(
                action === 'cancel' ? 'Cancel job?' : 'Withdraw quote?',
                '<p>' +
                    esc(ref(q)) +
                    ' · ' +
                    esc(cost(q)) +
                    '. ' +
                    (action === 'cancel'
                        ? 'Any reserved credit will return to the available balance.'
                        : 'A new quote will be needed to proceed.') +
                    '</p>',
                action === 'cancel' ? 'Confirm cancellation' : 'Withdraw',
                () => decide(q, action),
            );
        const own = q.requester === profile.id;
        let html =
            row(state(q) + ' · ' + ref(q), label(q.requester) + ' · ' + date(q)) +
            row(
                q.fileName || 'File ' + q.document.slice(0, 8),
                'Mapping ' +
                    q.mapping +
                    ' · ' +
                    (q.ruleTitle || 'Rule ' + q.policy.slice(0, 8)) +
                    ' · revision ' +
                    q.revision,
            ) +
            row(
                'Maximum ' + money(q.maximum),
                q.count + ' candidate rows × ' + money(q.rate) + ' per accepted row',
            );
        if (d.balance)
            html += row('Available ' + money(d.balance.available), 'Reserved ' + money(d.balance.reserved));
        if (q.retentionDays) html += row('Result access', q.retentionDays + ' days from acceptance');
        if (q.reference)
            html += row(
                q.reference.stock ? 'Digital stock · physical count required' : 'Reference catalog',
                q.reference.document.slice(0, 8) + ' · mapping ' + q.reference.mapping,
            );
        if (q.progress)
            html += row(
                q.progress.stage + ' · ' + q.progress.processed + ' of ' + q.count + ' rows',
                time(q.progress.updated),
            );
        if (q.counts)
            html += row(
                q.counts.version ? 'Review version ' + q.counts.version : 'Initial checks',
                q.counts.passed +
                    ' passed · ' +
                    q.counts.exceptions +
                    ' exceptions · ' +
                    q.counts.possibleMatches +
                    ' possible matches' +
                    (q.counts.version
                        ? ' · ' + q.counts.unresolved + ' unresolved · ' + q.counts.excluded + ' excluded'
                        : ''),
            );
        if (q.reason)
            html +=
                '<p>' +
                esc(q.reason) +
                (q.pilot || q.state === 'Accepted' ? '' : ' Credit released.') +
                '</p>';
        if (q.state === 'Queued') html += btn('b-open', 'Refresh status', id);
        if (q.state === 'Review' && q.counts?.pending)
            html += row(
                'Human review required',
                q.counts.pending + ' open · Resolve outstanding tasks before acknowledgement.',
                btn('r-job', 'View tasks', q.job),
            );
        else if (q.state === 'Review' || q.state === 'Accepted')
            html += row(
                q.state === 'Review' ? 'Ready for approval' : 'Delivery',
                q.state === 'Review'
                    ? 'Check the fixed preview and final amount.'
                    : 'Open the accepted version.',
                btn('z-open', q.state === 'Review' ? 'Review result' : 'View delivery', q.job, 'solid'),
            );
        html +=
            '<details><summary>Quote details</summary>' +
            row('Quote', q.quote) +
            row('Source digest', q.sourceHash) +
            (q.reference
                ? row('Reference digest', q.reference.sourceHash) +
                  row('Reference mapping', q.reference.mappingHash)
                : '') +
            row('Mapping digest', q.mappingHash) +
            row('Rule digest', q.ruleDigest) +
            row('Rate and terms', q.rateVersion + ' · ' + q.termsVersion) +
            (q.job ? row('Approved by ' + label(q.approver), q.job) : '') +
            '</details>';
        const terms = Object.values(q.terms)
            .map((t) => '<p>' + esc(t) + '</p>')
            .join('');
        html +=
            q.state === 'Open'
                ? terms + '<p>Initial checks must finish within 15 minutes of approval.</p>'
                : '<details><summary>Terms</summary>' + terms + '</details>';
        if (own || d.budget) {
            if (q.state === 'Open') html += btn('b-withdraw', 'Withdraw quote', id);
            if (pending(q)) html += btn('b-cancel', 'Cancel job', id);
        }
        let send;
        if (q.state === 'Open') {
            if (!d.budget) html += '<p>Waiting for the owner or a budget approver.</p>';
            else if (d.balance.available < q.maximum)
                html += '<p>Insufficient available credit. No funds have been reserved.</p>';
            else {
                html +=
                    '<label><input type="checkbox" name="consent" required> ' +
                    (q.pilot
                        ? 'I agree to the zero-fee pilot terms. No payment will be collected.'
                        : 'I authorize a hold of ' +
                          money(q.maximum) +
                          '. This is separate from final acceptance.') +
                    '</label>';
                send = q.pilot ? 'Start pilot' : 'Reserve and start';
            }
        }
        ask(q.job ? 'Job review' : 'Quote review', html, send, () => decide(q, 'submit'));
    }
    function act(action, id) {
        if (action === 'b-page') return list(Number(id));
        if (action === 'b-new') return offer();
        return show(id, action === 'b-open' ? null : action.slice(2));
    }
    return { slot, list, act };
})();
