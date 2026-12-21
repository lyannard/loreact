(() => {
    'use strict';
    const system = window.LoreactSystem;
    if (system.locked) return;
    if (window.LOREACT_CONFIG?.mode === 'api' && !window.LOREACT_CONFIG.workspaceIdentity) {
        system.problem('service');
        return;
    }
    if (!window.LoreactPreview.current()) {
        location.replace('login.html');
        return;
    }
    addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
    const remote = window.LOREACT_CONFIG?.mode === 'api', D = remote ? window.createLoreactApi(window.LOREACT_CONFIG, window.LoreactDemo) : window.LoreactDemo, $ = s => document.querySelector(s), esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])), rp = n => 'Rp' + Number(n).toLocaleString('id-ID'), date = s => new Date(s).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }), btn = (s, a, id = '', cls = 'secondary') => `<button type="button" class="${cls}" data-action="${a}" data-id="${esc(id)}">${esc(s)}</button>`, tag = s => `<span class="tag ${['Verified', 'Settled', 'Active', 'Passed', 'Confirmed', 'Closed (demo)'].includes(s) ? 'good' : ['Needs review', 'Failed', 'Flagged', 'Needs clarification', 'Awaiting acceptance', 'Draft', 'Tested', 'Open', 'Ready for review'].includes(s) ? 'warn' : ''}">${esc(s)}</span>`, table = (head, rows) => `<div class="panel table-scroll"><table><thead><tr>${head.map(t => `<th scope="col">${esc(t)}</th>`).join('')}</tr></thead><tbody>${rows.length ? rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('') : `<tr><td colspan="${head.length}" class="empty">No records yet.</td></tr>`}</tbody></table></div>`, title = (t, s, a = '') => `<div class="titlebar"><h1>${esc(t)}</h1>${a}</div><p class="sub">${esc(s)}</p>`, panel = (t, h) => `<section class="panel boxpad"><h2>${esc(t)}</h2>${h}</section>`, field = (id, label, body, hint = '') => `<div class="formrow"><label for="${id}">${label}</label>${body}${hint ? `<small>${hint}</small>` : ''}</div>`, input = (id, value = '', type = 'text', extra = '') => `<input id="${id}" type="${type}" value="${esc(value)}" ${extra}>`, select = (id, opts, val) => `<select id="${id}">${opts.map(([v, t]) => `<option value="${esc(v)}" ${v === val ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>`, kv = (a, b) => `<div class="kv"><span>${esc(a)}</span><strong>${esc(b)}</strong></div>`, empty = s => `<div class="empty">${esc(s)}</div>`, navs = [['Overview', '▦'], ['Jobs', '▣'], ['Review inbox', '▤'], ['Results', '▥'], ['Expert interviews', '▧'], ['Rules & knowledge', '◇'], ['Test & validation', '✓'], ['Billing', '▱'], ['Settings', '⚙'], ['Audit log', '◷']];
    const iconPaths = { "Overview": "<rect x=\"3\" y=\"3\" width=\"7\" height=\"7\" rx=\"1\"/><rect x=\"14\" y=\"3\" width=\"7\" height=\"7\" rx=\"1\"/><rect x=\"3\" y=\"14\" width=\"7\" height=\"7\" rx=\"1\"/><rect x=\"14\" y=\"14\" width=\"7\" height=\"7\" rx=\"1\"/>", "Jobs": "<rect x=\"3\" y=\"7\" width=\"18\" height=\"14\" rx=\"2\"/><path d=\"M8 7V4h8v3M3 12h18M10 12v2h4v-2\"/>", "Review inbox": "<path d=\"M4 4h16l2 10v6H2v-6L4 4Z M2 14h6l2 3h4l2-3h6\"/>", "Results": "<rect x=\"3\" y=\"3\" width=\"18\" height=\"18\" rx=\"2\"/><path d=\"M3 9h18M3 15h18M10 3v18\"/>", "Expert interviews": "<path d=\"M3 4h18v13H10l-5 4v-4H3zM7 8h10M7 12h6\"/>", "Rules & knowledge": "<rect x=\"3\" y=\"3\" width=\"7\" height=\"7\" rx=\"1\"/><rect x=\"14\" y=\"14\" width=\"7\" height=\"7\" rx=\"1\"/><path d=\"M10 6h7v8M6 10v7h8\"/>", "Test & validation": "<path d=\"M12 2l8 4v6c0 5-8 10-8 10s-8-5-8-10V6zM8 12l3 3 5-6\"/>", "Billing": "<rect x=\"3\" y=\"5\" width=\"18\" height=\"15\" rx=\"2\"/><path d=\"M3 10h18M7 15h4M14 15h3\"/>", "Settings": "<circle cx=\"12\" cy=\"12\" r=\"3\"/><path d=\"M12 2v4m0 12v4M2 12h4m12 0h4M5 5l3 3m8 8l3 3M19 5l-3 3m-8 8l-3 3\"/>", "Audit log": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><path d=\"M12 7v5l4 2\"/>" };
    const icon = n => `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${iconPaths[n] || ''}</svg>`;
    let page = 'Overview', selected = '', tab = 'Overview', filter = '', search = '', toastTimer, guide;
    const modal = $('#modal');
    modal.addEventListener('cancel', e => { if (modal.dataset.busy === 'true')
        e.preventDefault(); });
    function notify(s) { $('#toast').textContent = s; $('#toast').classList.add('show'); clearTimeout(toastTimer); toastTimer = setTimeout(() => $('#toast').classList.remove('show'), 3500); }
    function show(t, h, submit) { $('#modalBody').innerHTML = `<h2 id="modal-title">${esc(t)}</h2><form id="modalForm">${h}<p class="modal-error" role="alert" id="modalError"></p><div class="actions">${btn('Cancel', 'close')}${submit ? '<button class="primary" type="submit">Continue</button>' : ''}</div></form>`; if (!modal.open)
        modal.showModal(); $('#modalForm').onsubmit = async (e) => { e.preventDefault(); if (!submit)
        return; const b = e.submitter; if (modal.dataset.busy === 'true')
        return; modal.dataset.busy = 'true'; const controls = [...$('#modalForm').querySelectorAll('button')].filter(x => !x.disabled); controls.forEach(x => x.disabled = true); modal.setAttribute('aria-busy','true'); const label = b.textContent; b.textContent = 'Working…'; try {
        await submit();
        modal.close();
        render();
    }
    catch (err) {
        const message = $('#modalError');
        if (message) {
            message.textContent = err.message;
            message.tabIndex = -1;
            if (!document.querySelector('.lr-state[open]')) message.focus();
        }
    }
    finally {
        delete modal.dataset.busy;
        modal.removeAttribute('aria-busy');
        controls.forEach(x => x.disabled = false);
        b.textContent = label;
    } }; }
    function navigate(p, id = '', t = 'Overview') { if (!studio.allowed(p)) return notify('Switch to an authorized member to open this page.'); page = p; selected = id; tab = t; filter = ''; search = ''; $('#sidebar').classList.remove('open'); $('#menu').setAttribute('aria-expanded', 'false'); render(); $('#content').scrollTop = 0; $('#content').focus({ preventScroll: true }); $('#content').classList.remove('key-focus'); }
    function theme() { const dark = document.documentElement.classList.toggle('dark'); try {
        localStorage.setItem('loreact-theme', dark ? 'dark' : 'light');
    }
    catch { } document.documentElement.dataset.theme=dark?'dark':'light';syncLogo(); }
    function syncLogo() { $('#logo').src = document.documentElement.classList.contains('dark') ? 'assets/logo-light.png' : 'assets/logo.png'; }
    function renderNav(s) { $('#org').innerHTML = `<span class="avatar">${esc(s.company[0] || 'L')}</span><div><b>${esc(s.company)}</b><small>Demo workspace</small></div>`; $('#nav').innerHTML = navs.map(([n, i], idx) => `${idx === 4 ? '<label>Knowledge</label>' : idx === 7 ? '<label>Administration</label>' : ''}<button type="button" data-page="${esc(n)}" class="${page === n ? 'active' : ''}" ${page === n ? 'aria-current="page"' : ''}><span class="nav-icon" aria-hidden="true">${icon(n)}</span><span class="nav-label">${esc(n)}</span>${n === 'Review inbox' ? `<span class="count">${s.jobs.filter(j => j.status === 'Needs review').reduce((a, j) => a + j.counts.review, 0)}</span>` : ''}</button>`).join(''); $('#crumb').textContent = page + (selected && page === 'Jobs' ? ' / Job detail' : ''); }
    function jobsTable(s) { let js = s.jobs.filter(j => (!filter || j.status === filter) && (!search || (j.name + ' ' + j.supplier + ' ' + j.id).toLowerCase().includes(search.toLowerCase()))); if (!js.length) {
            if (filter || search) return panel('No matching jobs',
                '<p>Try a different name, supplier or status.</p>'+btn('Clear filters','clearJobs'));
            return panel('No jobs yet','<p>Supplier catalogs will appear here after submission.</p>');
        }
        return table(['Job', 'Supplier', 'Records', 'Verified', 'Status', ''], js.map(j => [`${btn(j.name, 'job', j.id, 'linkbtn')}<small>${esc(j.id)}</small>`, esc(j.supplier), j.counts.total, j.counts.verified, tag(j.status), btn('Open', 'job', j.id)])); }
    function metrics(a) { return `<div class="metrics">${a.map(([k, v]) => `<div class="metric"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join('')}</div>`; }
    function overview(s) { let pending = s.jobs.filter(j => j.status === 'Needs review'); return title('Overview', 'Manage supplier data, review exceptions and deliver accepted records.', btn('New job', 'newJob', '', 'primary')) + (!s.tourDone ? `<div class="hero-welcome"><div><h2>Get started with Loreact</h2><p>Follow a guided first job, one action at a time.</p></div>${btn('Continue setup', 'tour', '', 'primary')}</div>` : '') + metrics([['Active jobs', s.jobs.filter(j => !['Settled', 'Cancelled'].includes(j.status)).length], ['Verified records', s.jobs.filter(j => j.status !== 'Cancelled').reduce((a, j) => a + j.counts.verified, 0)], ['Needs review', pending.reduce((a, j) => a + j.counts.review, 0)], ['Available credits', rp(s.available)]]) + `<div class="section-head"><h2>Processing jobs</h2>${btn('View all', 'go', 'Jobs')}</div>` + jobsTable(s) + `<div class="section-head"><h2>Needs your attention</h2></div>` + panel('Review and approvals', pending.map(j => `<div class="listrow"><div><b>${esc(j.name)}</b><p>${j.counts.review} unresolved records</p></div>${btn('Review', 'job', j.id)}</div>`).join('') + s.rules.filter(r => r.status === 'Tested').map(r => `<div class="listrow"><div><b>${esc(r.name)}</b><p>Awaiting rule approval</p></div>${btn('Inspect', 'rule', r.id)}</div>`).join('') + (!pending.length && !s.rules.some(r => r.status === 'Tested') ? empty('No pending reviews or approvals.') : '')) + `<div class="section-head"><h2>Recent activity</h2></div>` + table(['Action', 'Details', 'Date'], s.audit.slice(0, 5).map(a => [esc(a.action), esc(a.detail), date(a.at)])); }
    function jobs(s) { if (selected) {
        if (!s.jobs.some(item=>item.id===selected))
            return panel('Job unavailable','<p>This job may have moved or been removed.</p>'+btn('All jobs','go','Jobs'));
        let j = D.getJob(selected), sum = D.summary(selected);
        let tabs = ['Overview', 'Sources', 'Agent activity', 'Exceptions', 'Results'];
        return `<div class="actions">${btn('← All jobs', 'go', 'Jobs')}</div>` + title(j.name, j.id + ' · ' + j.supplier, tag(j.status)) + `<div class="tabs" role="navigation" aria-label="Job sections">${tabs.map(t => btn(t, 'tab', t, tab === t ? 'active' : '')).join('')}</div>` + ({ Overview: () => jobProgress(j) + (j.error ? `<div class="notice"><strong>Processing failed.</strong> ${esc(j.error)}</div>` : '') + metrics([['Source records', sum.counts.total], ['Verified', sum.counts.verified], ['Needs review', sum.counts.review], ['Reserved', rp(j.reserved)]]) + panel('Job configuration', kv('Source', j.source) + kv('Rule version', j.rule.name + ' v' + j.rule.version) + kv('Required fields', j.rule.required.map(f => D.spec[f]).join(', ')) + kv('Unit result fee', rp(j.price)) + kv('Acceptance criteria', 'Required fields present and valid; evidence attached') + kv('Status', j.status)) + `<div class="actions">${btn('Review exceptions', 'tab', 'Exceptions')}${btn('View results', 'tab', 'Results')}${['Needs review', 'Awaiting acceptance', 'Queued', 'Processing', 'Failed'].includes(j.status) && !j.disputes.some(d=>d.status==='Open') ? btn('Cancel job', 'cancelJob', j.id) : ''}${remote && j.status === 'Failed' ? btn('Retry job', 'retryJob', j.id) : ''}${remote ? btn('Refresh', 'refresh') : ''}</div>`, Sources: () => sourceDetails(j, sum), 'Agent activity': () => `${remote ? '' : '<div class="notice">Local deterministic execution log. No live AI tool calls are simulated as real.</div>'}` + table(['Operation', 'Detail', 'Time'], j.logs.map(l => [esc(l.name), esc(l.detail), esc(new Date(l.at).toLocaleTimeString())])), Exceptions: () => reviewRows(j), Results: () => resultDetail(j, sum) })[tab]();
    } return title('Jobs', 'Configure, run and monitor supplier data processing.', btn('New job', 'newJob', '', 'primary')) + `<div class="filter">${input('searchJobs', search, 'search', 'placeholder="Search jobs" aria-label="Search jobs"')}${select('statusFilter', [['', 'All statuses'], ...['Queued', 'Processing', 'Needs review', 'Awaiting acceptance', 'Failed', 'Settled', 'Cancelled'].map(x => [x, x])], filter)}</div><div id="jobTable">${jobsTable(s)}</div>`; }
    function reviewRows(j) { return table(['Record', 'Detected issue', 'Source', ''], j.rows.filter(r => r.status === 'Needs review' && !['Settled', 'Cancelled'].includes(j.status)).map(r => [`${esc(r.name)}<small>${esc(r.sku)}</small>`, esc(r.errors.join('; ')), esc(j.source) + ' · ' + esc(r.sourceRef || ('Row ' + r.sourceRow)), r.match ? btn('Review match', 'reviewMatch', j.id + '|' + r.sku) : btn('Resolve', 'clarify', j.id + '|' + r.sku)])); }
    function inbox(s) { return title('Review inbox', 'Resolve missing or unsupported technical information before settlement.') + s.jobs.filter(j => j.status === 'Needs review').map(j => `<h2>${esc(j.name)}</h2>${reviewRows(D.getJob(j.id))}`).join('') + (!s.jobs.some(j => j.status === 'Needs review') ? panel('All caught up', empty('No unresolved records require your attention.')) : ''); }
    function resultDetail(j, sum) { let held=j.disputes.some(d=>d.status==='Open'),settled = j.status === 'Settled', visible = j.rows.filter(r => r.status === 'Verified'), locked = sum.counts.verified - visible.length; return metrics([['Submitted', sum.counts.total], ['Verified', sum.counts.verified], ['Unresolved', sum.counts.review], [settled?'Net charge':'Proposed fee', rp(settled?j.settled-(j.refunded||0):j.status==='Cancelled'?0:sum.counts.verified*j.price)]]) + `<div class="notice">${held ? 'A correction is under review. Settlement and downloads are paused.' : j.status==='Cancelled'?'This job was cancelled. No charge applies.':settled ? 'Settled results are available for export.' : (remote ? 'Fixed sample only. Full results require settlement.' : 'Fixed sample only. This local demo illustrates restricted previews; real access control must be enforced by the server.')}</div>` + table(['SKU', 'Component', 'Material', 'Dimensions (mm)', 'Unit cost', 'Evidence'], visible.map(r => [esc(r.sku), esc(r.name), esc(r.material), `${esc(r.diameter ?? '—')} × ${esc(r.length ?? '—')}`, r.unit === null ? '—' : rp(r.unit), btn('Inspect', 'evidence', j.id + '|' + r.sku)])) + (locked > 0 && j.status!=='Cancelled' ? `<div class="locked"><span aria-hidden="true">▣</span><b>${locked} verified records locked</b>Available after acceptance and settlement.</div>` : '') + panel('Settlement', kv('Verified eligible records', sum.counts.verified) + kv('Unresolved records (no fee)', sum.counts.review) + kv('Excluded records (no fee)', sum.counts.excluded || 0) + kv('Total charge', rp(settled ? j.settled : j.status==='Cancelled'?0:sum.counts.verified * j.price)) + kv('Reserved credits', rp(j.reserved)) + (j.refunded ? kv('Refunded', rp(j.refunded)) : '') + `<div class="actions section-gap">${held ? (settled?finance.invoiceLink(j.id):'') : settled ? btn('Download CSV', 'export', j.id, 'primary') + finance.invoiceLink(j.id) : ['Needs review', 'Awaiting acceptance'].includes(j.status) ? btn('Accept & unlock', 'settle', j.id, 'primary') : ''}${!held && ['Awaiting acceptance','Settled','Needs review'].includes(j.status) ? btn('Request correction', 'dispute', j.id) : ''}</div>`) + panel('Disputes', j.disputes.length ? j.disputes.map(d => `<div class="listrow"><div><b>${esc(d.reason)}</b><p>${esc(d.status)}${d.refund ? ' · ' + rp(d.refund) + ' refunded' : ''}</p></div>${d.status === 'Open' ? btn('Resolve dispute', 'resolveDispute', j.id + '|' + d.id) : ''}</div>`).join('') : empty('No disputes.')); }
    function results(s) {
        if (!s.jobs.length) return title('Results','Review verified records and export deliveries.') +
            panel('No results yet','<p>Completed processing jobs will appear here.</p>'+btn('View jobs','go','Jobs'));
        return title('Results', 'Review eligible records, approve charges and export settled datasets.') + s.jobs.map(j => `<div class="section-head"><h2>${esc(j.name)}</h2></div><div class="panel boxpad">${kv('Status', j.status) + kv('Verified / submitted', j.counts.verified + ' / ' + j.counts.total) + kv('Result fee', rp(j.status === 'Settled' ? j.settled-(j.refunded||0) : j.status==='Cancelled'?0:j.price * j.counts.verified))}${btn(j.status === 'Settled' ? 'View delivery' : 'Review results', 'jobResults', j.id, 'primary')}</div>`).join(''); }
    function rules(s) { if (selected) {
        let r = s.rules.find(r => r.id === selected);
        if (r)
            return knowledge.detail(r, s.rules);
    } return title('Rules & knowledge', 'Manage company-specific executable requirements and approval history.', btn('New rule', 'newRule', '', 'primary')) + table(['Rule', 'Version', 'Required fields', 'Status', ''], s.rules.map(r => [esc(r.name), r.version, r.required.length, tag(r.status), btn('Inspect', 'rule', r.id)])); }
    function tests(s) { return title('Test & validation', 'Run deterministic regression scenarios before activating a rule.') + s.rules.map(r => `<div class="section-head"><h2>${esc(r.name)} · v${r.version}</h2>${r.status !== 'Retired' ? btn('Run tests', 'runTests', r.id) : ''}</div>` + (r.tests.length ? table(['Scenario', 'Expected', 'Actual', 'Result'], r.tests.map(t => [esc(t.name), esc(t.expected), esc(t.actual), tag(t.actual === t.expected ? 'Passed' : 'Failed')])) : panel('Test history', empty('No test results recorded.')))).join(''); }
    function billing(s) { return finance.page(s,selected,tab); }
    function settings(s) { return title('Settings', 'Organization details and workspace preferences.') + `<div class="split2">${panel('Workspace', `<form id="settingsForm">${field('company', 'Company name', input('company', s.company, 'text', 'required maxlength="100"'))}${field('industry', 'Industry', input('industry', s.industry, 'text', 'required maxlength="100"'))}${field('retention', 'Proposed retention (days)', input('retention', s.retention, 'number', 'min="1" max="365" required'))}<label class="checkline"><input id="agreement" type="checkbox" ${s.agreement ? 'checked' : ''}>I have reviewed the preview <a href="terms.html" target="_blank" rel="noopener">terms</a> and <a href="privacy.html" target="_blank" rel="noopener">privacy policy</a>.</label><button class="primary">Save settings</button></form>`)}${panel('Demo environment', `<p>${remote ? 'Workspace changes are subject to backend permissions.' : 'These settings illustrate configuration. No real membership, retention or access-control service is connected.'}</p><div class="actions">${btn('Replay onboarding', 'tour')}</div>`)}</div>`; }
    function audit(s) { return title('Audit log', 'Review local demo actions and state changes.', btn('Export audit', 'auditExport')) + table(['Action', 'Details', 'Time'], s.audit.map(a => [esc(a.action), esc(a.detail), esc(new Date(a.at).toLocaleString())])); }
    function render() { if(!studio.ready()) return; let s = D.view(); renderNav(s); work.refresh(s); $('#content').innerHTML = `<div class="page">${work.page(page,selected) ?? studio.page(page,s,selected) ?? ({ Overview: overview, Jobs: jobs, 'Review inbox': inbox, Results: results,  'Rules & knowledge': rules, 'Test & validation': tests, Billing: billing, Settings: settings, 'Audit log': audit, Account: () => window.LoreactAccount.render(remote) })[page](s)}</div>`; let f = $('#statusFilter'); if (f)
        f.onchange = () => { filter = f.value; $('#jobTable').innerHTML = jobsTable(D.view()); }; let q = $('#searchJobs'); if (q)
        q.oninput = () => { search = q.value; $('#jobTable').innerHTML = jobsTable(D.view()); }; if ($('#settingsForm'))
        $('#settingsForm').onsubmit = async (e) => { e.preventDefault(); try {
            await D.settings({ company: studio.validCompany($('#company').value.trim()), industry: $('#industry').value.trim(), retention: +$('#retention').value, agreement: $('#agreement').checked });
            render();
            guide?.event('settings');
            notify('Settings saved');
        }
        catch (e) {
            notify(e.message);
        } }; window.LoreactAccount.syncProfile(remote); if (page === 'Account')
        window.LoreactAccount.bind({ remote, D, show, notify, render, guide }); studio.decorate(s); }
    function download(name, text, type = 'application/json') { let u = URL.createObjectURL(new Blob([text], { type })), a = document.createElement('a'); a.href = u; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); }
    async function csvExport(id) { if (remote) {
        let blob = await D.downloadResult(id);
        let u = URL.createObjectURL(blob), a = document.createElement('a');
        a.href = u;
        a.download = id + '.csv';
        a.click();
        setTimeout(() => URL.revokeObjectURL(u), 1000);
        return;
    } let rs = D.exportRows(id), keys = ['sku', 'name', 'category', 'material', 'diameter', 'length', 'pitch', 'pack', 'cost', 'unit', 'evidence']; let quote = v => '"' + String(v ?? '').replace(/^[\s\u0000-\u001f]*[=+\-@\t\r＝＋－＠]/, m => "'" + m).replaceAll('"', '""') + '"'; download(id + '.csv', [keys.join(','), ...rs.map(r => keys.map(k => quote(r[k])).join(','))].join('\r\n'), 'text/csv'); }
    function newJob(preferred) {
        const active = D.view().rules.filter(r => r.status === 'Active');
        if (!active.length) return studio.noRule();
        openCatalogImport({
            D, active, preferred, esc, rp, remote,
            topUp:studio.allowed('Billing') ? finance.checkout : null,
            done(id) {
                navigate('Jobs', id);
                guide?.event('job', id);
            }
        });
    }

    function sourceDetails(j, sum) {
        const info = kv('Filename', j.source) + kv('Type', j.sourceType || 'CSV') +
            (j.sheet ? kv('Worksheet', j.sheet) : '') + kv('Imported records', sum.counts.total);
        const columns = j.mapping ? table(['Loreact field', 'Source column'],
            LoreactDocuments.fields.map(k => [esc(LoreactDocuments.labels[k]), esc(j.mapping[k] || 'Skipped')])) : '';
        return panel('Source document', info) + (columns ? '<h2>Column mapping</h2>' + columns : '');
    }

    function jobProgress(j) {
        if (!['Queued','Processing'].includes(j.status)) return '';
        const known = Number.isInteger(j.processedRows) && j.processedRows >= 0 && j.totalRows > 0;
        return panel(esc(j.stage || j.status),
            '<progress aria-label="Processing records" ' +
            (known ? 'value="' + Number(j.processedRows) + '" max="' + Number(j.totalRows) + '"' : '') + '></progress>' +
            '<p role="status">' + (known ? j.processedRows + ' of ' + Number(j.totalRows) + ' records processed. ' : '') +
            'You can leave this page and return from Jobs.</p>');
    }
    function confirm(t, copy, fn) { show(t, `<p>${esc(copy)}</p>`, fn); }
    function searchModal() { show('Search workspace', `${field('globalSearch', 'Search pages, jobs or rules', input('globalSearch', '', 'search', 'placeholder="Search…"'))}<div id="searchList"></div>`); let draw = () => { let q = $('#globalSearch').value.toLowerCase(), s = D.view(); $('#searchList').innerHTML = [...[...navs,['My tasks'],['Notifications']].filter(([n]) => studio.allowed(n) && n.toLowerCase().includes(q)).map(([n]) => btn(n, 'go', n, 'linkbtn')), ...s.jobs.filter(j => j.name.toLowerCase().includes(q)).map(j => btn(j.name, 'job', j.id, 'linkbtn')), ...s.rules.filter(r => studio.allowed('Rules & knowledge') && r.name.toLowerCase().includes(q)).map(r => btn(r.name, 'rule', r.id, 'linkbtn'))].map(b => `<div class="step">${b}</div>`).join('') || empty('No matching items.'); }; $('#globalSearch').oninput = draw; draw(); $('#globalSearch').focus(); }
    document.addEventListener('click', async (e) => { let b = e.target.closest('[data-action],[data-page]'); if (!b)
        return; let a = b.dataset.action, id = b.dataset.id; try {
        let s = D.view();
        if(!studio.action(a,id)) return;
        if (b.dataset.page) {
            if (modal.open)
                modal.close();
            return navigate(b.dataset.page);
        }
        switch (a) {
            case 'go':
                if (modal.open)
                    modal.close();
                navigate(id);
                break;
            case 'job':
                if (modal.open)
                    modal.close();
                navigate('Jobs', id);
                break;
            case 'jobResults':
                navigate('Jobs', id, 'Results');
                break;
            case 'tab':
                tab = id;
                render();
                if (id === 'Results')
                    guide?.event('resultsTab', selected);
                break;
            case 'clearJobs':
                filter = search = '';
                render();
                $('#searchJobs')?.focus();
                break;
            case 'newJob':
                newJob(id);
                break;
            case 'close':
                modal.close();
                break;
            case 'theme':
                theme();
                break;
            case 'tour':
                if(modal.open)modal.close(); guide.start(true);
                break;
            case 'search':
                searchModal();
                break;
            case 'system':
                modal.close();
                system.status();
                break;
            case 'help':
                show('Help & support', `<p>Loreact processes synthetic supplier component records using approved deterministic rules. This framework does not invoke an AI model, charge money or authenticate real users.</p><p>Start with the guided interview, configure a rule, run tests, approve it, then create a sample job. Use Review inbox to resolve exceptions and Results to settle and download.</p><div class="actions">${btn('Workspace status', 'system')}${btn('Getting started', 'tour')}<a class="secondary" href="terms.html">Terms</a><a class="secondary" href="privacy.html">Privacy</a></div>`);
                break;
            case 'logout':
                confirm('Leave workspace?', remote ? 'End your authenticated session.' : 'Local demo progress remains in this browser.', async () => { studio.leave(); });
                break;
            case 'newRule':
                knowledge.edit();
                break;
            case 'rule':
                if (modal.open)
                    modal.close();
                navigate('Rules & knowledge', id);
                break;
            case 'revise': {
                let r = s.rules.find(x => x.id === id);
                knowledge.edit(r);
                break;
            }
            case 'editScenario':
            case 'addScenario': {
                const [key, number] = id.split('|');
                const index = number === undefined ? null : Number(number);
                const r = s.rules.find(x => x.id === key);
                const test = r.customTests?.[index];
                const values = test?.row || { material: 'SS304', diameter: 8, length: 40, pitch: 1.25, pack: 100, cost: 250000 };
                const fields = D.fields.map(f => field('scenario_' + f, D.spec[f], input('scenario_' + f,
                    values[f] ?? '', f === 'material' ? 'text' : 'number', f === 'material' ? 'maxlength="100"' : 'step="any"')));
                show(test ? 'Edit scenario' : 'Add validation scenario',
                    '<p>Leave a value blank to test a missing field. Saving clears earlier results.</p>' +
                    field('scenarioName', 'Scenario name', input('scenarioName', test?.name || '', 'text', 'required maxlength="100"')) +
                    fields.join('') + field('expected', 'Expected result', select('expected',
                        [['Verified', 'Verified'], ['Needs review', 'Needs review']], test?.expected || 'Verified')), () => {
                        const row = { sku: 'TEST', name: 'Synthetic test component' };
                        for (const f of D.fields) {
                            const value = $('#scenario_' + f).value.trim();
                            row[f] = value === '' ? null : f === 'material' ? value : Number(value);
                        }
                        return D.addScenario(key, $('#scenarioName').value, row, $('#expected').value, index);
                    });
                $('#modalForm button[type=submit]').textContent = 'Save scenario';
                break;
            }
            case 'runTests':
                await D.test(id);
                render();
                guide?.event('tests', id);
                const tests = D.view().rules.find(x => x.id === id).tests;
                const validation = $('.kr-validation');
                if (validation) {
                    validation.focus({preventScroll:true});
                    if ($('.kr-skip')?.offsetWidth) validation.scrollIntoView({block:'start'});
                }
                if (!validation) notify(!tests.length ? 'No test results yet.' :
                    tests.some(t => t.actual !== t.expected) ? 'Tests failed. Check the results.' : 'All tests passed');
                break;
            case 'activate':
                const candidate = s.rules.find(x => x.id === id);
                confirm('Activate ' + candidate.name + ' v' + candidate.version + '?',
                    'New jobs can use this version.' + (candidate.priorId ? ' Earlier versions will be retired.' : '') +
                    ' Existing jobs keep their original rules.', async () => { await D.activate(id); guide?.event('activate', id); });
                break;
            case 'retire':
                confirm('Retire rule?', 'New jobs cannot use this rule. Existing jobs are unchanged.', () => D.retire(id));
                break;
            case 'exportRule':
                download(id + '.json', JSON.stringify(s.rules.find(r => r.id === id), null, 2));
                break;
            case 'clarify': {
                let [jid, sku] = id.split('|'), j = D.getJob(jid), r = j.rows.find(r => r.sku === sku);
                show('Resolve ' + sku, `<p>${esc(r.name)} · ${esc(r.errors.join('; '))}</p>${D.fields.map(f => field(f, D.spec[f], input(f, r[f] ?? '', f === 'material' ? 'text' : 'number', f === 'material' ? 'maxlength="100"' : 'min="0" step="any"'))).join('')}${field('evidence', 'Evidence reference', '<textarea id="evidence" required maxlength="1000" placeholder="Confirmed source document and location"></textarea>')}<label class="checkline"><input type="checkbox" required>I confirm these values are supported by the stated evidence.</label>`, async () => { let v = {}; for (let f of D.fields)
                    v[f] = f === 'material' ? $('#' + f).value.trim() : $('#' + f).value === '' ? null : Number($('#' + f).value); await D.clarify(jid, sku, v, $('#evidence').value); guide?.event('review', jid); notify('Record revalidated'); });
                break;
            }
            case 'reviewMatch': {
                let [jid, sku] = id.split('|'), r = D.getJob(jid).rows.find(r => r.sku === sku);
                show('Review potential match', `<p>${esc(r.name)} shares the configured identity attributes with ${esc(r.match.sku)}. Similar attributes do not establish identical supplier part numbers. No record is merged automatically.</p>${field('matchDecision', 'Decision', select('matchDecision', [['keep', 'Keep as a distinct supplier listing'], ['exclude', 'Exclude confirmed duplicate (no result fee)']], 'keep'))}${field('matchEvidence', 'Reason and evidence', '<textarea id="matchEvidence" required maxlength="1000"></textarea>')}<label class="checkline"><input type="checkbox" required>I confirm this decision against available evidence.</label>`, async () => { await D.reviewMatch(jid, sku, $('#matchDecision').value, $('#matchEvidence').value); guide?.event('review', jid); });
                break;
            }
            case 'evidence': {
                let [jid, sku] = id.split('|'), r = D.getJob(jid).rows.find(r => r.sku === sku);
                if (!r)
                    throw Error('Record not available');
                show('Source evidence', kv('SKU', r.sku) + kv('Source reference', r.sourceRef || ('Row ' + r.sourceRow)) + `<p class="wraptext">${esc(r.evidence)}</p>` + (r.raw ? `<h3>Original source attributes</h3><pre class="codebox">${esc(JSON.stringify(r.raw, null, 2))}</pre>` : '') + (r.fieldEvidence ? '<h3>Field evidence</h3>' + table(['Original column', 'Value'],
                    Object.entries(r.fieldEvidence).map(([key,v]) => [esc(v?.column || key), esc(v?.value ?? (typeof v === 'string' ? v : '—'))])) : '') + kv('Package price', r.cost == null ? '—' : rp(r.cost)) + kv('Package quantity', r.pack ?? '—') + kv('Unit price', r.unit == null ? '—' : rp(r.unit)));
                break;
            }
            case 'settle': {
                let j = D.summary(id);
                finance.confirmSettlement(j,()=>guide?.event('settle', id));
                break;
            }
            case 'refresh':
                if (remote) {
                    await D.refresh();
                    render();
                    notify('Workspace refreshed');
                }
                break;
            case 'retryJob':
                confirm('Retry failed job?', 'Resume the same authorized job without a second reservation.', () => D.retry(id));
                break;
            case 'cancelJob':
                confirm('Cancel job?', 'The reserved demo credits will be released. No results are delivered.', () => D.cancel(id));
                break;
            case 'export':
                await csvExport(id);
                guide?.event('export', id);
                notify('CSV generated');
                break;
            case 'dispute':
                show('Request correction', field('reason', 'Describe the defect against agreed criteria', '<textarea id="reason" required maxlength="1000"></textarea>'), () => D.dispute(id, $('#reason').value));
                break;
            case 'resolveDispute': {
                let [j, d] = id.split('|');
                show('Resolve dispute', `<p>Close the local dispute. If a settled record is defective, return an agreed simulated credit amount. Previously downloaded files cannot be recalled.</p>${field('refund', 'Demo refund (IDR)', input('refund', 0, 'number', `min="0" max="${D.summary(j).settled - (D.summary(j).refunded || 0)}" step="1" required`))}`, async () => {
                    const amount = +$('#refund').value;
                    await D.resolve(j,d,amount);
                    notify(amount ? 'Credits returned · Credit note issued' : 'Dispute closed');
                });
                $('#modalForm button[type=submit]').textContent='Resolve dispute';
                break;
            }
            case 'auditExport':
                download('loreact-audit.json', JSON.stringify(s.audit, null, 2));
                break;

        }
    }
    catch (e) {
        notify(e.message);
    } });
    $('#menu').onclick = () => { let open = $('#sidebar').classList.toggle('open'); $('#menu').setAttribute('aria-expanded', String(open)); };
    document.addEventListener('keydown', e => { if (!$('#stage').hidden||$('#coach')||$('.catalog')) return; if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        searchModal();
    } if (e.key === 'Escape') {
        $('#sidebar').classList.remove('open');
        $('#menu').setAttribute('aria-expanded', 'false');
    } });

    const knowledge = LoreactKnowledge.create({D, esc, btn, tag, panel, field, input, show, navigate, notify, modal});
    const audio = LoreactChimes.create();
    const studio = createStudio({audio, knowledge, D, navigate, render, show, notify, modal, field, input, select, btn, tag, kv, panel, table, title, esc, download, theme, current:()=>({page,selected,tab})});
    if (!remote) D.bindBillingRole(()=>studio.ready() && studio.allowed('Billing'));
    const finance = createBilling({
        D,remote,navigate,render,notify,show,field,input,select,title,kv,rp,esc,download,
        authorized:()=>studio.allowed('Billing'),current:()=>({page,selected,tab})
    });
    const work = createWorkCenter({
        D, remote, context:studio.workContext, current:()=>({page,selected,tab}),
        navigate, render, show, modal, notify, esc, field, input, select, title, icon:studio.icon, audio
    });
    guide = studio.guide;
    studio.boot();
    system.ready(window.LoreactPreview.current(),studio.changed);
    if (remote) {
        let delay = 2000;
        async function poll() {
            const id = selected;
            try {
                if (page === 'Jobs' && id && !document.hidden && !$('dialog[open]') &&
                    ['Queued', 'Processing'].includes(D.summary(id).status)) {
                    await D.refresh();
                    if (page === 'Jobs' && selected === id && !$('dialog[open]')) render();
                    delay = 2000;
                }
            } catch {
                if (delay === 2000) notify('Could not refresh the job. Retrying automatically.');
                delay = Math.min(delay * 2, 10000);
            } finally { setTimeout(poll, delay); }
        }
        setTimeout(poll, delay);
    }
})();