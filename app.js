'use strict';
const $ = id => document.getElementById(id);
const money = n => 'Rp' + n.toLocaleString('id-ID');
const stages = [...document.querySelectorAll('.stage')];
const descriptions = ['Capture source files and specialist knowledge.', 'Compile approved decisions into structured rules.', 'Check evidence; stop when information is missing.', 'Deliver only supported, accepted sample records.'];
let step = 0, approved = false, activeRecord = 0;
const sample = [{ sku: 'HG-001', name: 'Concealed cabinet hinge', category: 'Cabinet hinge', angle: 110, pack: 50, cost: 400000 }, { sku: 'HG-002', name: 'Inset hinge', category: 'Cabinet hinge', angle: null, pack: 25, cost: 225000 }];
function setStep(n) { step = Math.max(0, Math.min(3, n)); stages.forEach((s, i) => { s.classList.toggle('is-active', i === step); s.querySelector('button').setAttribute('aria-pressed', String(i === step)); s.classList.remove('flash'); }); void stages[step].offsetWidth; stages[step].classList.add('flash'); }
stages.forEach((s, i) => s.querySelector('button').addEventListener('click', () => setStep(i)));
function updateExport() { $('export').disabled = !$('accept-0').checked && !$('accept-1').checked; }
['accept-0', 'accept-1'].forEach(id => $(id).addEventListener('change', updateExport));
function renderApproval() { $('accept-1').disabled = !approved; if (!approved)
    $('accept-1').checked = false; updateExport(); $('angle-out').textContent = approved ? '95°' : '–'; $('second-status').textContent = approved ? '✓ Verified (example)' : '! Requires review'; $('second-status').className = approved ? 'ok small' : 'warn small'; $('review').textContent = approved ? 'View approved evidence ↗' : 'Inspect evidence ↗'; renderRecord(activeRecord); }
$('reset').addEventListener('click', () => { approved = false; $('accept-0').checked = false; renderApproval(); setStep(0); $('rule-status').textContent = 'Pending'; $('rule-status').className = 'warn'; $('approve-rule').disabled = false; $('rule-note').textContent = 'Illustrative rule approval only; no production changes.'; });
const dlg = $('evidence-dialog');
function openEvidence(title, content, review = false) { $('dialog-title').textContent = title; $('dialog-content').textContent = content; $('review-actions').classList.toggle('hidden', !review || approved); if (!dlg.open)
    dlg.showModal(); }
$('review').addEventListener('click', () => openEvidence('Review HG-002', approved ? 'Supplemental manufacturer sheet confirmed: 95°.' : 'Supplier sheet 01 lists HG-002 but does not contain an opening angle. The record cannot pass until evidence is confirmed.', true));
$('close-dialog').addEventListener('click', () => dlg.close());
dlg.addEventListener('click', e => { if (e.target === dlg) {
    const r = dlg.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
        dlg.close();
} });
$('confirm-evidence').addEventListener('click', () => { approved = true; renderApproval(); dlg.close(); setStep(3); });
function renderRecord(n) { activeRecord = n; const r = sample[n], angle = r.angle ?? (approved ? 95 : null); $('record-title').textContent = r.name; document.querySelectorAll('[data-record]').forEach(b => { const selected = Number(b.dataset.record) === n; b.classList.toggle('active', selected); b.setAttribute('aria-pressed', String(selected)); }); const rows = [['Category', r.category, 'Source', `Example manufacturer sheet 01: ${r.name}.`], ['Opening angle', angle === null ? 'Missing' : angle + '°', angle === null ? 'Review' : n === 1 ? 'Supplement' : 'Source', angle === null ? 'The supplier sheet omits opening angle.' : n === 1 ? 'Confirmed supplemental sheet: HG-002, 95°.' : 'Example manufacturer sheet 01: HG-001, 110 DEG.'], ['Pack quantity', r.pack, 'Source', `Sheet 01: ${r.pack}PCS/BOX.`], ['Package cost', money(r.cost), 'Source', `Sheet 01: IDR ${r.cost}.`], ['Unit cost', money(r.cost / r.pack), 'Calculated', `${money(r.cost)} ÷ ${r.pack} = ${money(r.cost / r.pack)}.`]]; const body = $('evidence-table'); body.replaceChildren(); rows.forEach(([field, value, label, detail]) => { const tr = document.createElement('tr'); [field, value].forEach(v => { const td = document.createElement('td'); td.textContent = v; tr.append(td); }); const td = document.createElement('td'), b = document.createElement('button'); b.type = 'button'; b.className = 'evidence-link'; b.textContent = label + ' ↗'; b.addEventListener('click', () => openEvidence(`${r.sku} / ${field}`, detail, label === 'Review')); td.append(b); tr.append(td); body.append(tr); }); $('evidence-summary').textContent = angle === null ? '! Requires review: opening angle is unsupported.' : '✓ All displayed required fields supported.'; $('evidence-summary').style.color = angle === null ? 'var(--warn)' : 'var(--green)'; }
document.querySelectorAll('[data-record]').forEach(b => b.addEventListener('click', () => renderRecord(Number(b.dataset.record))));
$('export').addEventListener('click', () => { const records = sample.filter((r, i) => $('accept-' + i).checked && (i === 0 || approved)); const csv = ['sku,product,opening_angle_deg,pack_quantity,package_cost_idr,unit_cost_idr', ...records.map(r => [r.sku, r.name, r.angle ?? 95, r.pack, r.cost, r.cost / r.pack].join(','))].join('\r\n'); const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' })); const a = document.createElement('a'); a.href = url; a.download = 'loreact-synthetic-results.csv'; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000); });
const process = [['Ask the questions that matter.', 'An adaptive interview captures how an expert classifies products, resolves conflicts and knows when to stop.', ['Expert interview', 'Decision + exception', 'Structured knowledge']], ['Turn decisions into rules.', 'A proposed rule is represented as structured data with explicit inputs, conditions and outputs.', ['Expert decision', 'Typed business rule', 'Versioned proposal']], ['Find the gaps before release.', 'Example tests check normal cases and conflicting specifications. Unresolved cases return to the specialist.', ['Test scenario', 'Expected vs actual', 'Approve or revise']], ['Execute within approved boundaries.', 'The proposed agent reads documents and invokes validated tools; critical actions pause for authorization.', ['Source documents', 'Approved rules + tools', 'Human checkpoint']], ['Deliver evidence-backed work.', 'Customers review completed records. Only accepted results become billable under the proposed model.', ['Verified records', 'Customer acceptance', 'Authorized export']]];
document.querySelectorAll('[data-process]').forEach(b => b.addEventListener('click', () => { const i = Number(b.dataset.process); document.querySelectorAll('[data-process]').forEach(x => { x.classList.toggle('selected', x === b); x.setAttribute('aria-pressed', String(x === b)); }); $('process-tag').textContent = `STEP 0${i + 1} / 05`; $('process-title').textContent = process[i][0]; $('process-copy').textContent = process[i][1]; const art = $('process-art'); art.replaceChildren(); process[i][2].forEach((v, j) => { if (j) {
    const arrow = document.createElement('span');
    arrow.textContent = '↓';
    art.append(arrow);
} const d = document.createElement('div'); d.className = 'art-node' + (j === 1 ? ' active-art' : ''); d.textContent = v; art.append(d); }); }));
$('approve-rule').addEventListener('click', () => { $('rule-status').textContent = 'Approved · v1'; $('rule-status').className = 'ok'; $('approve-rule').disabled = true; $('rule-note').textContent = 'Example version approved. No production changes were made.'; });
function calculate() { const v = Number($('volume').value); $('accepted').max = String(v); const a = Math.max(0, Math.min(v, Number($('accepted').value))); $('accepted').value = String(a); const price = Math.min(1000000, Math.max(0, Math.floor(Number($('price').value) || 0))); $('vol-out').textContent = v.toLocaleString('id-ID'); $('accepted-out').textContent = a.toLocaleString('id-ID'); $('unresolved').textContent = (v - a).toLocaleString('id-ID'); $('total').textContent = money(a * price); $('calc-fill').style.width = (100 * a / v) + '%'; }
['volume', 'accepted', 'price'].forEach(id => $(id).addEventListener('input', calculate));
$('price').addEventListener('change', () => { $('price').value = String(Math.min(1000000, Math.max(0, Math.floor(Number($('price').value) || 0)))); calculate(); });
const menu = document.querySelector('.menu'), nav = $('navlinks');
function closeMenu() { menu.setAttribute('aria-expanded', 'false'); nav.classList.remove('open'); document.body.classList.remove('menu-open'); menu.querySelector('span').textContent = '+'; }
function openMenu() { menu.setAttribute('aria-expanded', 'true'); nav.classList.add('open'); document.body.classList.add('menu-open'); menu.querySelector('span').textContent = '×'; }
menu.addEventListener('click', () => { const open = menu.getAttribute('aria-expanded') === 'true'; open ? closeMenu() : openMenu(); });
nav.querySelectorAll('a').forEach(a => a.addEventListener('click', closeMenu));
document.addEventListener('pointerdown', e => { if (nav.classList.contains('open') && !e.target.closest('.header'))
    closeMenu(); });
matchMedia('(max-width:900px)').addEventListener('change', closeMenu);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.classList.contains('open')) {
    closeMenu();
    menu.focus();
} });
setStep(0);
renderRecord(0);
calculate();
updateExport();
// Lightweight scroll effects, theme and workspace search.
const header = document.querySelector('.header'), ink = document.querySelector('.ink-field');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let frame = false;
function scrollEffect() { header.classList.toggle('scrolled', scrollY > 16); frame = false; }
addEventListener('scroll', () => { if (!frame) {
    frame = true;
    requestAnimationFrame(scrollEffect);
} }, { passive: true });
scrollEffect();
const theme = $('theme');
function themeSet(dark) { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; theme.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme'); try {
    localStorage.setItem('loreact-theme', dark ? 'dark' : 'light');
}
catch { } }
try {
    themeSet(localStorage.getItem('loreact-theme') === 'dark');
}
catch { }
theme.addEventListener('click', () => themeSet(document.documentElement.dataset.theme !== 'dark'));
const search = $('workspace-search');
function filterWorkspace() { let n = 0; const q = search.value.trim().toLowerCase(); document.querySelectorAll('.stage-body > :is(.file,.note,.rule,.check,.exception,.result,.entry)').forEach(el => { const show = !q || el.textContent.toLowerCase().includes(q); el.classList.toggle('search-hidden', !show); if (show)
    n++; }); $('no-matches').hidden = n > 0; }
search.addEventListener('input', filterWorkspace);
$('reset').addEventListener('click', () => { search.value = ''; filterWorkspace(); });
const brandImages = document.querySelectorAll('.brand img');
function syncBrand() { const dark = document.documentElement.dataset.theme === 'dark'; brandImages.forEach(el => { el.src = dark ? 'assets/logo-light.png' : 'assets/logo.png'; el.style.filter = 'none'; }); theme.innerHTML = dark ? '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/></svg>' : '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M20.9 13.4A9 9 0 0 1 10.6 3.1a9 9 0 1 0 10.3 10.3Z"/></svg>'; }
new MutationObserver(syncBrand).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
syncBrand();
