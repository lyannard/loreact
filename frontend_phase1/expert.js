'use strict';

const ExpertDesk = (() => {
    const path = () => base + '/' + org.id + '/knowledge';
    const get = (id) => api(path() + '/' + id);
    const target = (d) => ({ item: d.id, version: d.version });
    const send = (action, d, body = {}) => api(path(), { action, ...(d ? target(d) : {}), ...body });
    const check = (name, copy, required = true) =>
        '<label class="check"><input type="checkbox" name="' +
        name +
        '" ' +
        (required ? 'required' : '') +
        '>' +
        esc(copy) +
        '</label>';
    const choice = (name, label, list, selected = '') =>
        select(name, label, [['', 'Choose…'], ...list], selected);
    const slot = () => '<div id="expertDesk" aria-live="polite">Loading…</div>';
    const actions = (body) => '<div class="actions">' + body + '</div>';
    let directoryInfo,
        device = '',
        live;

    const canApprove = () => manager() || org.permissions.includes('approval');
    const fieldName = (k) => docs.labels[k].replace(' (mm)', '');
    const reference = (key) => {
        const [document, v] = key.split('/');
        return { document, version: Number(v) };
    };
    async function documents() {
        if (!directory.documents) return [];
        const list = [];
        for (let offset = 0; offset < 500; offset += 25) {
            const result = await api(base + '/' + org.id + '/documents?offset=' + offset);
            for (const d of result.items)
                if (d.version) list.push([d.id + '/' + d.version, d.name + ' · v' + d.version]);
            if (!result.more) break;
        }
        return list;
    }
    async function list() {
        const host = $('expertDesk');
        if (!host) return;
        try {
            const info = await api(path());
            if (!host.isConnected) return;
            directoryInfo = info;
            const records = info.items.filter(
                (i) =>
                    i.kind ===
                    (page === 'Interviews' ? 'session' : page === 'Jobs' ? 'assessment' : 'policy'),
            );
            const html = records
                .map((i) => {
                    const own = i.author === profile.id;
                    const state = i.state;
                    const session = i.kind === 'session';
                    let controls = tag(state);
                    if (session) {
                        if (
                            own &&
                            ['Scheduled', 'Paused', 'Live'].includes(state) &&
                            i.starts <= Math.floor(Date.now() / 1000)
                        )
                            controls += btn(
                                'k-join',
                                state === 'Scheduled' ? 'Join' : 'Reconnect',
                                i.id,
                                'solid',
                            );
                        if (state === 'Confirmed' || state === 'Review')
                            controls += btn(
                                'k-open',
                                state === 'Review' && own ? 'Review answers' : 'Transcript',
                                i.id,
                            );
                        if (state === 'Confirmed' && own) controls += btn('k-draft', 'Create rule', i.id);
                        if (!['Cancelled', 'Confirmed'].includes(state))
                            controls += btn('k-cancel', 'Cancel', i.id);
                    } else if (i.kind === 'assessment') controls += btn('k-open', 'View results', i.id);
                    else {
                        controls += btn('k-open', state === 'Draft' ? 'Review & test' : 'Details', i.id);
                        if (state === 'Active' && directory.documents)
                            controls += btn('k-run', 'Evaluate file', i.id);
                    }
                    return row(
                        i.title,
                        (session
                            ? label(i.author) + ' · '
                            : i.revision
                              ? 'Version ' + i.revision + ' · '
                              : '') + time(i.starts || i.created),
                        controls,
                    );
                })
                .join('');
            host.innerHTML =
                html ||
                '<p>' +
                    ({
                        Interviews: 'Start now or schedule a session with an expert.',
                        Jobs: 'Choose an active rule in Rules to evaluate an approved document.',
                    }[page] || 'Confirm an interview transcript to create your first executable rule.') +
                    '</p>';
        } catch (error) {
            if (host.isConnected) host.innerHTML = esc(error.message) + btn('k-retry', 'Retry');
        }
    }
    async function done(message, next = page) {
        InterviewCall.leave();
        await load(next);
        pop.close();
        tell(message);
    }
    function start() {
        ask(
            'New interview',
            input('title', 'Decision or process') +
                select(
                    'expert',
                    'Participant',
                    org.members
                        .filter((m) => m.role !== 'Employee' && (manager() || m.id === profile.id))
                        .map((m) => [m.id, m.name || m.email]),
                    profile.id,
                ) +
                '<label>Start time · ' +
                esc(Intl.DateTimeFormat().resolvedOptions().timeZone) +
                '<input type="datetime-local" name="starts"></label><p>Leave blank to start now. Only the assigned expert can answer.</p>',
            'Continue',
            async (v) => {
                const item = await send('start', null, {
                    ...v,
                    starts: v.starts ? Math.floor(Date.parse(v.starts) / 1000) : 0,
                    zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
                });
                await load('Interviews');
                if (!v.starts && v.expert === profile.id) return setup(await get(item.id));
                return done('Interview scheduled.');
            },
        );
    }
    async function setup(d) {
        const refs = d.state === 'Scheduled' ? await documents() : [];
        const info = await api(path());
        if (!pop.open && page !== 'Interviews') return;
        ask(
            d.title,
            '<p>Capture a repeatable decision, its exceptions and examples. Your answers are available to you and organization managers.</p>' +
                (refs.length
                    ? select('ref', 'Approved reference', [['', 'No reference'], ...refs], '', false)
                    : '') +
                '<details><summary>Check devices</summary><label>Microphone<select id="micChoice"><option value="">Default input</option></select></label><meter id="level" min="0" max="1" value="0"></meter><div class="actions"><button type="button" id="testMic">Test mic</button></div><label>Device voice<select id="speakerChoice"></select></label><label>Speaking pace<select id="pace"><option value="0.88">Slower</option><option value="1" selected>Normal</option><option value="1.12">Faster</option></select></label><div class="actions"><button type="button" id="testVoice">Preview voice</button><button type="button" id="testCamera">Toggle camera</button></div><p>Local camera preview only. Video stays on this device.</p><video id="camera" autoplay muted playsinline hidden></video><p id="deviceStatus" role="status"></p></details>' +
                check(
                    'consent',
                    'I agree to save my written answers and corrections for rule review. Raw audio is not stored by Loreact.',
                ) +
                check('autoplay', 'Read each question aloud automatically.', false) +
                (info.dialogue || info.voice || info.synthesis
                    ? check(
                          'processing',
                          'Allow the configured providers to process ' +
                              [
                                  info.dialogue ? 'transcript and mapped field names for AI follow-ups' : '',
                                  info.synthesis ? 'question text for speech playback' : '',
                                  info.voice ? 'dictation audio for transcription' : '',
                              ]
                                  .filter(Boolean)
                                  .join(' and ') +
                              '. Optional.',
                          false,
                      )
                    : '<p>Guided text mode. AI follow-ups and dictation are unavailable.</p>'),
            'Join interview',
            async (v) => {
                device = $('micChoice').value;
                const item = await send('join', d, {
                    consent: true,
                    processing: !!v.processing,
                    reference: v.ref ? reference(v.ref) : null,
                });
                directoryInfo = info;
                if (!pop.open) return;
                InterviewCall.enter();
                InterviewCall.preferences(v.autoplay, info.synthesis && v.processing);
                await room(item.id);
            },
        );
        InterviewCall.deviceSetup();
    }
    async function room(id) {
        const d = await get(id);
        if (!pop.open) return;
        if (d.state === 'Review') return transcript(d);
        live = d;
        const count = d.turns.length;
        const assistant = directoryInfo.dialogue && d.processing;
        const voice = directoryInfo.voice && d.processing;
        ask(
            d.title,
            '<div class="f-stage"><img src="/assets/symbol-light.png" alt=""><strong>' +
                esc(d.question) +
                '</strong><span>' +
                count +
                ' answers saved · ' +
                (d.providerEvents.at(-1)?.turn === count && d.providerEvents.at(-1)?.status === 'Received'
                    ? 'AI follow-up'
                    : 'Guided question') +
                '</span></div>' +
                actions(
                    '<button type="button" id="speakQuestion">Read aloud</button><button type="button" id="interrupt">Stop audio</button>',
                ) +
                '<label>Your answer<textarea id="answerBox" required maxlength="2000" rows="4"></textarea></label>' +
                (voice
                    ? actions(
                          '<button type="button" id="recordVoice">Dictate answer</button><button type="button" disabled id="voiceMute">Mute & discard</button>',
                      )
                    : '') +
                '<p id="deviceStatus" role="status"></p>' +
                actions(
                    btn('k-pause', 'Pause', id) + (count >= 4 ? btn('k-finish', 'Finish & review', id) : ''),
                ),
            'Save answer',
            async () => {
                const value = $('answerBox').value.trim();
                if (!value || value.length > 2000) throw Error('Enter 1–2,000 characters.');
                InterviewCall.enter();
                const item = await send('answer', d, { answer: value });
                if (assistant && count < 19) {
                    $('deviceStatus').textContent = 'Answer saved. Requesting a follow-up…';
                    const result = await api(path() + '/followup', target(item)).catch(() => null);
                    if (!result?.available) tell('AI unavailable. Continue with the guided question.');
                }
                await room(id);
            },
        );
        pop.querySelector('[data-do=close]').textContent = 'Leave';
        InterviewCall.controls(d, path(), device, async () => {
            const current = await get(id);
            if (current.state !== 'Live' || current.turns.length !== count) throw Error();
            d.version = current.version;
        });
    }
    function transcript(d) {
        InterviewCall.leave();
        const edit = d.state === 'Review' && d.author === profile.id;
        ask(
            d.title,
            '<div class="k-record">' +
                (d.reference
                    ? '<p>' +
                      esc(d.reference.sheet) +
                      ' · mapping v' +
                      d.reference.version +
                      ' · ' +
                      esc(Object.keys(d.reference.columns).join(', ')) +
                      '</p>'
                    : '') +
                d.turns
                    .map((t) =>
                        section(
                            t.id + '. ' + esc(t.question),
                            '<p>' +
                                esc(t.answer) +
                                '</p>' +
                                (edit ? btn('k-correct', 'Correct', d.id + '/' + t.id) : ''),
                        ),
                    )
                    .join('') +
                (d.suggestions?.length
                    ? section(
                          'Proposed fields',
                          d.suggestions
                              .map((f) => row(fieldName(f.field), 'Answer ' + f.turn + ' · ' + f.quote))
                              .join(''),
                      )
                    : '') +
                (d.gaps?.length ? '<p>Open questions · ' + esc(d.gaps.join(' · ')) + '</p>' : '') +
                actions(btn('k-text', 'Download transcript', d.id)) +
                '</div>' +
                (edit
                    ? check(
                          'confirm',
                          'I checked these answers. Only confirmed statements may be used for rules.',
                      )
                    : ''),
            edit ? 'Confirm transcript' : '',
            async () => {
                await send('confirm', d, { confirmed: true });
                await done('Transcript confirmed.');
            },
        );
    }
    function correction(d, n) {
        ask(
            'Correct answer',
            '<p>' +
                esc(d.turns[n - 1].question) +
                '</p><label>Answer<textarea name="answer" required maxlength="2000">' +
                esc(d.turns[n - 1].answer) +
                '</textarea></label>',
            'Save correction',
            async (v) => {
                await send('correct', d, { turn: n, answer: v.answer });
                transcript(await get(d.id));
            },
        );
    }
    function editor(d, parent, copy = parent) {
        const r = copy?.rule;
        const choices = d.turns.map((t) => [t.id, 'Answer ' + t.id + ' · ' + t.answer.slice(0, 50)]);
        const labels = docs.fields
            .map((k) => {
                const identity = ['category', 'material', 'diameter', 'length', 'pitch'].includes(k);
                const selected = r?.identityFields.includes(k)
                    ? 'match'
                    : r?.requiredFields.includes(k) || ['sku', 'name'].includes(k)
                      ? 'required'
                      : '';
                const suggested = d.suggestions?.find((s) => s.field === k);
                return (
                    '<div class="k-pair">' +
                    select(
                        'role-' + k,
                        fieldName(k),
                        [
                            ...(['sku', 'name'].includes(k) ? [] : [['', 'Optional']]),
                            ['required', 'Required'],
                            ...(identity ? [['match', 'Required for matching']] : []),
                        ],
                        selected,
                        false,
                    ) +
                    select(
                        'cite-' + k,
                        'Source answer',
                        [['', 'Choose evidence'], ...choices],
                        copy?.evidence[k] ?? suggested?.turn ?? '',
                        false,
                    ) +
                    '</div>'
                );
            })
            .join('');
        const examples = Array.from({ length: 3 }, (_, i) => {
            const example = copy?.examples[i];
            return (
                '<fieldset><legend>Example ' +
                (i + 1) +
                '</legend><div class="source-fields">' +
                docs.fields
                    .map(
                        (k) =>
                            '<label>' +
                            esc(fieldName(k)) +
                            '<input name="sample-' +
                            i +
                            '-' +
                            k +
                            '" maxlength="200" value="' +
                            esc(example?.values[k] || '') +
                            '"></label>',
                    )
                    .join('') +
                select(
                    'unit-' + i,
                    'Unit',
                    ['mm', 'cm', 'in'].map((x) => [x, x]),
                    example?.unit || 'mm',
                ) +
                choice(
                    'expected-' + i,
                    'Expected outcome',
                    [
                        ['Pass', 'Pass'],
                        ['Review', 'Review'],
                    ],
                    example?.expected || '',
                ) +
                '</div></fieldset>'
            );
        }).join('');
        const aliases = Object.entries(r?.materialAliases || {})
            .map(([k, v]) => k + ' = ' + v)
            .join('\n');
        ask(
            parent ? 'New rule revision' : 'Create rule',
            '<div class="k-record">' +
                input('title', 'Rule name', r?.name || d.title) +
                '<details><summary>Confirmed interview</summary>' +
                d.turns.map((t) => '<p>' + t.id + '. ' + esc(t.answer) + '</p>').join('') +
                '</details>' +
                '<p>Choose at least one matching field. Link each required field to a confirmed answer. Missing values and potential matches go to review.</p>' +
                labels +
                '<label>Material aliases · one per line<textarea name="aliases" placeholder="Use short name = full name">' +
                esc(aliases) +
                '</textarea></label>' +
                select(
                    'aliasSource',
                    'Alias evidence',
                    [['', 'No aliases'], ...choices],
                    copy?.evidence['alias:' + Object.keys(r?.materialAliases || {})[0]] || '',
                    false,
                ) +
                '<h3>Independent checks</h3><p>Use three different examples. Start with one that passes, include a review case and test a boundary. Set the expected outcomes before running. Prices use IDR per pack. Dimensions convert to millimetres.</p>' +
                examples +
                check(
                    'confirm',
                    'The cited answers support these requirements and I have checked the expected outcomes.',
                ) +
                '</div>',
            'Save draft',
            async (v) => {
                const requiredFields = [],
                    identityFields = [],
                    evidence = {},
                    materialAliases = Object.create(null);
                for (const key of docs.fields)
                    if (v['role-' + key]) {
                        requiredFields.push(key);
                        if (v['role-' + key] === 'match') identityFields.push(key);
                        evidence[key] = Number(v['cite-' + key]);
                        if (!evidence[key]) throw Error('Select evidence for ' + fieldName(key) + '.');
                    }
                if (!identityFields.length) throw Error('Choose at least one required matching field.');
                if (requiredFields.includes('cost') && !requiredFields.includes('pack'))
                    throw Error('Package price requires quantity.');
                for (const line of v.aliases.split('\n').filter((s) => s.trim())) {
                    const pair = line.split('=').map((x) => x.trim());
                    if (
                        pair.length !== 2 ||
                        !pair[0] ||
                        !pair[1] ||
                        !v.aliasSource ||
                        Object.hasOwn(materialAliases, pair[0])
                    )
                        throw Error('Check each alias and select its supporting answer.');
                    materialAliases[pair[0]] = pair[1];
                    evidence['alias:' + pair[0]] = Number(v.aliasSource);
                }
                const rule = {
                    name: v.title,
                    schemaVersion: 1,
                    requiredFields,
                    identityFields,
                    materialAliases,
                    unitPolicy: { canonical: 'mm', allowed: ['mm', 'cm', 'in'] },
                    pricePolicy: { currency: 'IDR', rounding: 'HALF_UP', scale: 2 },
                    onMissing: 'review',
                    onMatch: 'review',
                };
                const cases = [0, 1, 2].map((i) => ({
                    unit: v['unit-' + i],
                    expected: v['expected-' + i],
                    values: Object.fromEntries(
                        docs.fields
                            .map((k) => [k, v['sample-' + i + '-' + k].trim()])
                            .filter(([, val]) => val),
                    ),
                }));
                const next = await send('draft', d, {
                    rule,
                    evidence,
                    examples: cases,
                    previous: parent?.id || null,
                    confirmed: true,
                });
                await load('Rules');
                await policy(await get(next.id));
            },
        );
    }
    async function policy(d) {
        const editable = manager() || profile.id === d.author;
        const active = d.state === 'Active',
            draft = d.state === 'Draft';
        const source = d.session ? await get(d.session).catch(() => null) : null;
        const old = d.previous ? await get(d.previous) : null;

        const summary = (r) =>
            '<p>Required · ' +
            esc(r.requiredFields.join(', ')) +
            '</p><p>Matching · ' +
            esc(r.identityFields.join(', ')) +
            '</p><p>Aliases · ' +
            esc(
                Object.entries(r.materialAliases)
                    .map((x) => x.join(' → '))
                    .join(', ') || 'None',
            ) +
            '</p>';
        ask(
            d.title + ' · v' + d.revision,
            '<div class="k-record">' +
                tag(d.state) +
                '<div class="source-fields">' +
                (old ? section('Previous version', summary(old.rule)) : '') +
                section('This version', summary(d.rule)) +
                '</div>' +
                (source
                    ? '<details><summary>Supporting answers</summary>' +
                      Object.entries(d.evidence)
                          .map(
                              ([k, n]) =>
                                  '<p>' +
                                  esc(k) +
                                  ' · ' +
                                  n +
                                  '. ' +
                                  esc(source.turns[n - 1].answer) +
                                  '</p>',
                          )
                          .join('') +
                      '</details>'
                    : '') +
                (d.examples || [])
                    .map((e, i) =>
                        row(
                            'Example ' + (i + 1),
                            Object.entries(e.values)
                                .map((x) => x.join(' = '))
                                .join(', ') +
                                ' · ' +
                                e.unit,
                            'Expected ' +
                                esc(e.expected) +
                                ' · ' +
                                esc(d.tests?.[i]?.actual || 'Untested') +
                                (d.tests?.[i]?.issues?.length
                                    ? ' · ' + esc(d.tests[i].issues.join(', '))
                                    : ''),
                        ),
                    )
                    .join('') +
                (d.tests || [])
                    .filter((t) => t.missing)
                    .map((t) => row('Missing ' + t.missing, 'Expected review', esc(t.actual)))
                    .join('') +
                (draft && d.tests?.length && !d.tested
                    ? '<p role="alert">One or more outcomes differ. Revise the rule or examples and run the tests again.</p>'
                    : '') +
                '<small>Version digest · ' +
                esc(d.digest) +
                '</small>' +
                actions(
                    btn('k-json', 'Export rule', d.id) +
                        (source && editable && (draft || active) ? btn('k-edit', 'Revise', d.id) : '') +
                        (editable && draft
                            ? btn('k-test', 'Run tests', d.id, 'solid') + btn('k-withdraw', 'Withdraw', d.id)
                            : '') +
                        (manager() && active ? btn('k-retire', 'Retire', d.id) : '') +
                        (source && editable && active && old
                            ? btn('k-rollback', 'Restore previous as draft', d.id)
                            : ''),
                ) +
                '</div>' +
                (draft && d.tested && canApprove() && source
                    ? check(
                          'approve',
                          'I reviewed the evidence and passing tests. Activate this version for new evaluations.',
                      )
                    : ''),
            draft && d.tested && canApprove() && source ? 'Activate rule' : '',
            async () => {
                await send('approve', d, { digest: d.digest, confirmed: true });
                await done('Rule activated.', 'Rules');
            },
        );
    }
    async function perform(action, id) {
        if (action === 'k-new') return start();
        if (action === 'k-retry') return list();
        const [key, index] = id.split('/');
        if (['k-pause', 'k-finish'].includes(action)) {
            if ($('answerBox').value.trim()) throw Error('Save or clear the current answer first.');
            InterviewCall.leave();
            await send(action.slice(2), live);
            if (action === 'k-finish') return transcript(await get(key));
            return done('Interview paused.');
        }
        const d = await get(key);
        switch (action) {
            case 'k-join':
                return setup(d);
            case 'k-correct':
                return correction(d, Number(index));
            case 'k-text':
                return LoreactDelivery.save(
                    'interview-' + d.id + '.txt',
                    d.turns.map((t) => t.id + '. ' + t.question + '\n' + t.answer).join('\n\n'),
                    'text/plain',
                );
            case 'k-draft':
                return editor(d);
            case 'k-edit':
                return editor(await get(d.session), d);
            case 'k-rollback': {
                const previous = await get(d.previous);
                return editor(await get(previous.session), d, previous);
            }
            case 'k-test':
                await send('test', d);
                return policy(await get(d.id));
            case 'k-json':
                return download(d);
            case 'k-cancel':
            case 'k-withdraw':
            case 'k-retire':
                return ask(
                    'Confirm change',
                    '<p>' + esc(d.title) + ' · ' + esc(action.slice(2)) + '?</p>',
                    'Confirm',
                    async () => {
                        await send(action.slice(2), d);
                        await done('Saved.');
                    },
                );
            case 'k-run': {
                const files = await documents();
                if (!files.length) throw Error('Approve a mapping in Documents first.');
                return ask(
                    'Evaluate document',
                    choice('ref', 'Approved mapping', files) +
                        '<p>' +
                        esc(d.title) +
                        ' · v' +
                        d.revision +
                        '. This check does not incur a charge or release a paid result.</p>',
                    'Evaluate',
                    async (v) => {
                        const saved = await send('evaluate', d, { reference: reference(v.ref) });
                        await done('Evaluation saved.', 'Jobs');
                        await perform('k-open', saved.id);
                    },
                );
            }
            case 'k-open':
                if (d.kind === 'session') return transcript(d);
                if (d.kind === 'policy') return policy(d);
                return ask(
                    d.title,
                    '<div class="k-record"><p>Replay matched · ' +
                        esc(d.reference.sheet) +
                        ' · mapping v' +
                        d.reference.version +
                        '</p>' +
                        d.results
                            .map((result, i) =>
                                row(
                                    'Row ' + (i + 1) + (d.diagnosticOnly ? '' : ' · ' + (result.values.sku || 'Missing SKU')),
                                    result.issues.join(' · ') || (d.diagnosticOnly ? 'Rule check' : result.values.name),
                                    tag(result.status),
                                ),
                            )
                            .join('') +
                        '<small>Result digest · ' +
                        esc(d.resultHash) +
                        '</small></div>',
                    '',
                );
        }
    }
    return { list, slot, perform };
})();
