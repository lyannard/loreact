/* Review UI and shared, JSON-safe rule model. No model or network access here. */
(function (root) {
    'use strict';
    const keys = ['material', 'diameter', 'length', 'pitch'];
    const topics = ['Required fields', 'Missing values', 'Corrections', 'Matching'];
    const policies = [
        'A missing required value sends the record to review.',
        'Hold the record for a person to review. Never fill a gap by guessing.',
        'Require a source reference for every correction. Check the corrected record again.',
        'If all selected values are present and equal, flag the later listing. A person decides whether to keep or exclude it.'
    ];

    function definition(name, required, identity = keys) {
        if (!name.trim() || name.trim().length > 100) throw Error('Enter a rule name of up to 100 characters.');
        if (!required.length || !required.every(k => [...keys, 'pack', 'cost'].includes(k)))
            throw Error('Choose at least one required attribute.');
        if (!identity.length || !identity.every(k => keys.includes(k)))
            throw Error('Choose at least one matching field.');
        return {
            schemaVersion: 1, name: name.trim(),
            requiredFields: [...new Set(['sku', 'name', ...required])],
            identityFields: [...new Set(identity)],
            materialAliases: {
                'ss 304': 'SS304', 'stainless steel 304': 'SS304',
                'ss 316': 'SS316', 'stainless steel 316': 'SS316'
            },
            unitPolicy: { canonical: 'mm', allowed: ['mm'] },
            pricePolicy: { currency: 'IDR', rounding: 'HALF_UP', scale: 2 },
            onMissing: 'review', onMatch: 'review'
        };
    }

    function initial(item, suggested) {
        return {
            step: 0, required: item.fields || item.suggestions?.[0]?.required || suggested, identity: item.suggestions?.[3]?.identity || [...keys],
            decisions: topics.map(() => ({ state: 'Pending', note: '' }))
        };
    }

    function create({ D, esc: e, btn, tag, panel, field, input, show, navigate, notify, modal }) {
        const $ = selector => document.querySelector(selector);
        const names = fields => fields.map(k => D.spec[k]).join(', ');
        const checked = name => Array.from(document.querySelectorAll('input[name="' + name + '"]:checked'), x => x.value);
        const checks = (name, selected, fields) => `<div class="kr-checks">${fields.map(k =>
            `<label><input type="checkbox" name="${name}" value="${k}" ${selected.includes(k) ? 'checked' : ''}>${e(D.spec[k])}</label>`
        ).join('')}</div>`;
        const controls = (step, data) => step === 0
            ? '<p>SKU and name are always required. Select the other fields a supplier must provide.</p>' + checks('kr-required', data.required, D.fields)
            : step === 3 ? '<p>Compare listings using these fields.</p>' + checks('kr-identity', data.identity, keys) : '';
        const move = (n, label, style = 'secondary') =>
            `<button type="button" class="${style}" data-review="${n}">${label}</button>`;

        function review(item, suggested, time, expert) {
            const data = item.review || initial(item, suggested);
            const { step, decisions } = data;
            const count = decisions.filter(d => d.state === 'Confirmed').length;
            const heading = `<div class="kr-bar"><h2 tabindex="-1" id="kr-title">Verify knowledge</h2>
                <span>${count} of 4 confirmed</span></div>`;
            const steps = topics.map((topic, n) => {
                const state = decisions[n].state;
                return `<button type="button" data-review="${n}" aria-current="${step === n ? 'step' : 'false'}"
                    aria-label="${topic}, ${state}"><span class="kr-num" data-state="${state}">${state === 'Confirmed' ? '✓' : state === 'Flagged' ? '!' : n + 1}</span>${topic}</button>`;
            }).join('');
            let body;
            if (step === 4) {
                body = `<div class="kr-final"><h3>Review decisions</h3>${topics.map((topic, n) => {
                    const d = decisions[n];
                    return `<div class="kr-row"><div><strong>${topic}</strong> ${tag(d.state)}
                        <p>${n === 0 ? 'SKU, name' + (data.required.length ? ', ' + e(names(data.required)) : '') : n === 3 ? e(names(data.identity) || 'Choose matching fields') : policies[n]}</p>
                        ${d.note ? '<p>Note · ' + e(d.note) + '</p>' : ''}</div>${move(n, 'Review')}</div>`;
                }).join('')}
                ${count === 4 ? `<label class="kr-approval"><input type="checkbox" id="approved">I confirm these decisions match the workflow. Notes are for people only.</label>
                    <div class="kr-bar"><span>Tests and approval are required before use.</span>
                    <button class="primary" data-review="create" disabled>Create draft rule</button></div>`
                    : '<p>Resolve all flagged or pending decisions before creating a rule.</p>'}</div>`;
            } else {
                const a = item.answers[step + 1];
                const suggestion = item.suggestions?.[step];
                const caution = suggestion?.concern || (step === 0 && /\b(no|not|unless|except|optional|never|sometimes)\b/i.test(a.answer)
                    ? 'This answer may contain an exception. Check which fields are always required.' : '');
                const decision = decisions[step];
                body = `<div class="kr-body">
                    <div class="kr-source">
                        <div class="kr-bar"><strong>${e(expert)}</strong><span>Answer ${step + 2} · ${time(a.at || 0)}</span></div>
                        <p>${e(a.question)}</p><blockquote>${e(a.answer)}</blockquote>
                        <button class="linkbtn" type="button" data-ui="correct" data-key="${step + 1}">Correct answer</button>
                        ${step === 0 && !suggestion ? '<p class="kr-hint">Preview suggestions use keywords. Check for exceptions and negative wording.</p>' : ''}
                    </div>
                    <div class="kr-decision">
                        <div class="kr-bar"><h3>${topics[step]}</h3>${tag(decision.state)}</div>
                        ${suggestion?.summary ? '<p>' + e(suggestion.summary) + '</p>' : ''}
                        ${caution ? '<p class="kr-caution">' + e(caution) + '</p>' : ''}
                        ${controls(step, data)}
                        <p>${policies[step]}</p>
                        <label for="kr-note">Review note</label>
                        <textarea id="kr-note" rows="2" maxlength="600" placeholder="Explain a change or an open question">${e(decision.note)}</textarea>
                        <div class="kr-actions">${move('flag', 'Flag for review')}${move('confirm', 'Confirm & continue', 'primary')}</div>
                    </div></div>`;
            }
            return `<section class="panel kr" id="kr-review">${heading}
                <div class="kr-nav" role="group" aria-label="Review decisions">${steps}</div>${body}
                <div class="kr-footer">${move('save', 'Save draft')}${step < 4 ? move(4, 'All decisions') : ''}</div>
                <div role="alert" class="kr-error"></div></section>`;
        }

        document.addEventListener('click', event => {
            if (!event.target.closest('[data-validate]')) return;
            $('.kr-validation').focus({ preventScroll: true });
            $('.kr-validation').scrollIntoView({ block: 'start' });
        });

        document.addEventListener('change', event => {
            if (event.target.id === 'approved' && $('#kr-review'))
                $('[data-review="create"]').disabled = !event.target.checked;
            if (event.target.closest('#kr-review .kr-decision')) {
                $('.kr-error').textContent = '';
                const badge = $('.kr-decision .tag');
                badge.textContent = 'Unsaved';
                badge.className = 'tag warn';
            }
        });

        function collect(item, suggested) {
            const data = item.review || initial(item, suggested);
            const n = data.step;
            if (n < 4) {
                const d = data.decisions[n];
                const before = JSON.stringify(data);
                if (n === 0) data.required = checked('kr-required');
                if (n === 3) data.identity = checked('kr-identity');
                d.note = $('#kr-note').value.trim();
                if (before !== JSON.stringify(data) && d.state === 'Confirmed') d.state = 'Pending';
            }
            return data;
        }

        async function decide(item, suggested, action) {
            const data = collect(item, suggested);
            const n = data.step;
            if (action === 'create') {
                if (!$('#approved')?.checked) throw Error('Confirm your decisions first.');
                const id = await D.createReviewedRule(item.id, item.reviewVersion || 0);
                navigate('Rules & knowledge', id);
                return;
            }
            if (n < 4) {
                const d = data.decisions[n];
                if (action === 'flag') {
                    if (!d.note) throw Error('Add a note explaining what needs clarification.');
                    d.state = 'Flagged';
                }
                if (action === 'confirm') {
                    if (n === 0 && !data.required.length) throw Error('Select at least one required attribute.');
                    if (n === 3 && !data.identity.length) throw Error('Select at least one matching field.');
                    d.state = 'Confirmed';
                }
            }
            if (action === 'flag' || action === 'confirm') {
                const remaining = data.decisions.findIndex((d, index) => index > n && d.state === 'Pending');
                data.step = remaining === -1 ? 4 : remaining;
            }
            else if (action !== 'save') data.step = Number(action);
            await D.saveKnowledge(item.id, item.reviewVersion || 0, data);
            navigate('Expert interviews', item.id);
            $('#kr-title')?.focus({ preventScroll: true });
            $('#kr-review')?.scrollIntoView({ block: 'start' });
            if (action === 'save') notify('Review draft saved');
        }

        function edit(existing) {
            const match = existing?.definition?.identityFields || keys;
            const help = existing ? 'This creates a new draft. The previous version and existing jobs stay unchanged.' : 'Define which records need a person to review them.';
            show(existing ? 'Revise rule' : 'New rule', `<div class="kr-editor"><p>${help}</p>
                ${field('ruleName', 'Rule name', input('ruleName', existing?.name || '', 'text', 'required maxlength="100"'))}
                <fieldset><legend>Required fields</legend>${controls(0, { required: existing?.required || D.fields })}</fieldset>
                <fieldset><legend>Matching fields</legend>${controls(3, { identity: match })}<p>${policies[3]}</p></fieldset>
                ${field('ruleSource', existing ? 'Reason for revision' : 'Source or instructions', '<textarea id="ruleSource" rows="3" required maxlength="1500"></textarea>', 'This note does not change the checks above.')}
                </div>`, async () => {
                const note = $('#ruleSource').value.trim();
                if (!note) throw Error('Provide a source or reason.');
                const name = $('#ruleName').value.trim();
                const required = checked('kr-required');
                const model = definition(name, required, checked('kr-identity'));
                const id = await D.draft(name, required, existing ? existing.source : note, existing?.id, model, existing ? note : '');
                navigate('Rules & knowledge', id);
            });
            modal.querySelector('[type=submit]').textContent = 'Create draft';
        }

        function detail(r, all) {
            const match = r.definition?.identityFields || keys;
            const prior = all.find(x => x.id === r.priorId);
            const newer = all.find(x => x.priorId === r.id);
            const failed = r.tests.filter(t => t.actual !== t.expected);
            const passed = r.tests.length && !failed.length;
            const editable = ['Draft', 'Tested'].includes(r.status) && !newer;
            const changes = [];
            if (prior) {
                if (r.name !== prior.name) changes.push('Renamed from ' + prior.name);
                for (const [label, prev, next] of [['Required', prior.required, r.required], ['Matching', prior.definition?.identityFields || keys, match]]) {
                    for (const k of D.fields) {
                        if (next.includes(k) !== prev.includes(k))
                            changes.push(label + ' · ' + (next.includes(k) ? 'Added ' : 'Removed ') + D.spec[k]);
                    }
                }
            }
            const origin = r.knowledge;
            const history = prior ? `<div class="kr-diff"><strong>Changes from v${prior.version}</strong>
                ${(changes.length ? changes : ['No field changes']).map(c => '<p>' + e(c) + '</p>').join('')}
                <p>${e(r.reason || '')}</p>${btn('View v' + prior.version, 'rule', prior.id)}</div>` : '';
            const rows = D.fields.map(k => `<div class="kr-row"><span>${e(D.spec[k])}</span>
                <span>${r.required.includes(k) ? 'Required' : 'Optional'}${match.includes(k) ? ' · Match' : ''}</span></div>`).join('');
            const evidence = origin ? origin.decisions.map((d, n) => `<details><summary>${topics[n]} · Answer ${n + 2}</summary>
                <blockquote>${e(origin.answers[n + 1].answer)}</blockquote><p>${policies[n]}</p>
                ${d.note ? '<p>Note · ' + e(d.note) + '</p>' : ''}</details>`).join('') +
                btn('Open interview', 'interview', origin.interviewId) : `<p class="kr-text">${e(r.source)}</p>`;
            const run = r.status !== 'Retired' && !newer;
            const tests = (r.customTests || []).map((t, n) => `<div class="kr-row"><span>${e(t.name)} · Expected ${e(t.expected)}</span>
                ${editable ? btn('Edit', 'editScenario', r.id + '|' + n) : ''}</div>`).join('');
            const example = D.compareRules?.(r.id);
            const comparison = example ? `<details class="kr-example"><summary>Sample comparison · Different thread pitches</summary>
                <p>Two SS304 bolts have the same diameter and length. Their thread pitches are 1.25 mm and 1.5 mm.</p>
                ${prior ? '<p>v' + prior.version + ' · ' + e(example.previous) + '</p>' : ''}
                <p>v${r.version} · ${e(example.current)}</p></details>` : '';
            const actions = [
                run ? btn('Run tests', 'runTests', r.id, passed ? 'secondary' : 'primary') : '',
                editable && passed && r.status === 'Tested' ? btn('Approve & activate', 'activate', r.id, 'primary') : '',
                editable ? btn('Add scenario', 'addScenario', r.id) : '',
                r.status === 'Active' ? btn('Retire', 'retire', r.id) : ''
            ].join('');
            const outcomes = [...failed, ...r.tests.filter(t => t.actual === t.expected)].map(t =>
                `<details ${t.expected !== t.actual ? 'open' : ''}><summary>${tag(t.expected === t.actual ? 'Passed' : 'Failed')} ${e(t.name)}</summary>
                <p>Expected ${e(t.expected)} · Actual ${e(t.actual)}</p>
                <p>${e(t.reasons?.join(' · ') || 'All supplied values passed the checks.')}</p>
                <p>${D.fields.map(k => e(D.spec[k]) + ': ' + e(t.row?.[k] ?? '—')).join(' · ')}</p></details>`).join('');
            return btn('← Rules', 'go', 'Rules & knowledge') + titleFor(r) +
                `<button type="button" class="secondary kr-skip" data-validate>
                    ${failed.length ? 'Review failed tests (' + failed.length + ')' : 'Go to validation'}</button>` +
                `<div class="kr-grid"><div>
                ${panel('Rule definition', `<p>SKU and name are required. Missing required values go to review.</p>${rows}
                    <p>${policies[3]}</p>${comparison}${history}
                    <div class="kr-actions">${newer ? btn('Open v' + newer.version, 'rule', newer.id) : btn('Revise rule', 'revise', r.id)}${btn('Export JSON', 'exportRule', r.id)}</div>`)}
                ${panel('Source knowledge', (prior ? '<p>Original evidence. Revisions are shown in the version history.</p>' : '') + evidence)}
                </div><div class="kr-validation" tabindex="-1">
                ${panel('Validation', `<p role="status">${!r.tests.length ? 'Run the checks before activation.' : (r.tests.length - failed.length) + ' of ' + r.tests.length + ' passed.'}${failed.length ? ' Resolve failures before approval.' : ''}</p>
                    <div class="kr-actions">${actions}</div>${tests ? '<h3>Custom scenarios</h3>' + tests : ''}
                    ${outcomes ? '<h3>Test results</h3>' + outcomes : ''}`)}
                </div></div>`;
        }
        function titleFor(r) {
            return `<div class="titlebar"><h1>${e(r.name)}</h1>${tag(r.status)}</div><p class="sub">Version ${r.version} · ${e(r.id)}</p>`;
        }
        return { review, decide, edit, detail, collect };
    }
    root.LoreactKnowledge = { create, definition, initial };
    if (typeof module !== 'undefined') module.exports = root.LoreactKnowledge;
})(typeof window !== 'undefined' ? window : globalThis);
