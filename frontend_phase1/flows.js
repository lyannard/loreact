'use strict';
const Flow8 = (() => {
    const sound = LoreactChimes.create();
    const eligible = (j) => j.state === 'Accepted' && !j.hold && !j.erased;
    const schedule = () => items('meeting').filter((m) => m.state !== 'Cancelled');
    const prefs = () => org.personal || {};
    const byDate = (a, b) => a.starts - b.starts;
    const format = (x) => x.replace(/([a-z])([A-Z])/g, '$1 $2');
    const caption = {
        returnJob: 'Correction requested',
        closeCase: 'Dispute closed',
        respond: 'Resolution proposed',
        dispute: 'Dispute opened',
        archive: 'Archived',
        cancelJob: 'Cancelled',
        erase: 'Contents removed',
    };
    const challenge = () =>
        input(
            'password',
            'Current password',
            '',
            'type="password" autocomplete="current-password" maxlength="128"',
        );
    const pin = () =>
        input(
            'factorCode',
            'Authenticator code or recovery key',
            '',
            'autocomplete="one-time-code" maxlength="64"',
        );
    const testSummary = (r) =>
        (r.tests || [])
            .map((t) =>
                row(
                    t.fields.map((k) => docs.labels[k]).join(', ') || 'No fields',
                    t.missing.length
                        ? 'Missing ' + t.missing.map((k) => docs.labels[k]).join(', ')
                        : 'All required fields present',
                    tag(
                        t.actual === t.expected ? 'Matched' : 'Expected ' + t.expected + ' · Got ' + t.actual,
                    ),
                ),
            )
            .join('');
    function queue() {
        return items('job').filter(
            (i) => i.hold || i.state === 'Changes requested' || (manager() && i.state === 'Ready'),
        );
    }
    const status = (i) =>
        i.erased
            ? 'Removed'
            : i.hold
              ? i.reply
                  ? 'Response ready'
                  : 'Disputed'
              : i.archived
                ? 'Archived'
                : i.state;
    function jobRow(i) {
        return row(
            i.title,
            i.ruleTitle + ' · ' + time(i.created),
            tag(status(i)) + btn('inspect', 'View', i.id),
        );
    }
    function review() {
        return (
            title('Inbox', 'Assignments, interviews and reviews that need your attention.') +
            section(
                'Assigned to you',
                items('task')
                    .filter((t) => t.state === 'Open' && t.assignee === profile.id)
                    .map(taskRow)
                    .join('') +
                    schedule()
                        .filter((m) => m.assignee === profile.id)
                        .sort(byDate)
                        .map((m) =>
                            row(
                                m.title,
                                time(m.starts),
                                btn('begin', m.state === 'Started' ? 'Resume' : 'Join', m.id),
                            ),
                        )
                        .join('') || '<p>No open assignments.</p>',
            ) +
            section(
                'Supplier documents',
                queue().map(jobRow).join('') || '<p>No documents need review.</p>',
            ) +
            (manager()
                ? section(
                      'Proposed rules',
                      items('rule')
                          .filter((r) => r.state === 'Draft')
                          .map((r) => row(r.title, 'Awaiting approval', btn('go', 'View rules', 'Rules')))
                          .join('') || '<p>No drafts awaiting approval.</p>',
                  )
                : '')
        );
    }
    function results() {
        const list = items('job').filter((i) => i.state === 'Accepted' || i.archived);
        return (
            title(
                'Results',
                'Review completed jobs, resolve disputes and download accepted records.',
                btn('go', 'Data exports', 'Data exports'),
            ) +
            ResultDesk.slot() +
            section(
                'Manual deliveries',
                list
                    .filter((i) => !i.archived)
                    .map(jobRow)
                    .join('') || '<p>No manual deliveries yet.</p>',
            ) +
            section(
                'Archive',
                list
                    .filter((i) => i.archived)
                    .map(jobRow)
                    .join('') || '<p>No archived jobs.</p>',
            )
        );
    }
    function tests() {
        return (
            title('Test & validation', 'Review executable rules and run your examples before activation.') + section('Executable rules',ExpertDesk.slot()) +
            (items('rule')
                .filter((r) => r.state === 'Draft' || r.state === 'Active')
                .map((r) =>
                    section(
                        r.title + ' · v' + (r.revision || 1),
                        '<p>Required fields include SKU, component name and ' +
                            esc(r.required.map((k) => docs.labels[k]).join(', ')) +
                            '.</p>' +
                            testSummary(r) +
                            (r.state === 'Active'
                                ? '<p>Approved version. Use Rules to manage revisions.</p>'
                                : manager() || r.author === profile.id
                                  ? '<p>' +
                                    (r.tests?.some((t) => t.actual !== t.expected)
                                        ? 'A scenario failed. Edit the draft to reset tests, then run checks again.'
                                        : tested(r)
                                          ? 'Checks passed. An administrator can now approve this draft.'
                                          : 'Run the complete example and one missing-field check per required column.') +
                                    '</p><div class="actions">' +
                                    btn('runChecks', 'Run checks', r.id, 'solid') +
                                    btn('scenario', 'Custom scenario', r.id) +
                                    btn('editRule', 'Edit draft', r.id) +
                                    (manager() && tested(r) ? btn('approve', 'Approve', r.id) : '') +
                                    '</div>'
                                  : '<p>The author or an administrator can test this draft.</p>'),
                    ),
                )
                .join('') || section('No rules yet', btn('go', 'Open rules', 'Rules')))
        );
    }
    function meetings() {
        return section(
            'Scheduled interviews',
            schedule()
                .sort(byDate)
                .map((m) =>
                    row(
                        m.title,
                        time(m.starts) + ' · ' + label(m.assignee),
                        (m.assignee === profile.id
                            ? btn('begin', m.state === 'Started' ? 'Resume' : 'Join', m.id, 'solid')
                            : '') + btn('cancelMeeting', 'Cancel', m.id),
                    ),
                )
                .join('') || '<p>No interviews scheduled.</p>',
        );
    }
    function security() {
        return section(
            'Two-step verification',
            row(
                'Authenticator app',
                profile.factorEnabled
                    ? profile.recoveryAvailable
                        ? 'Enabled · Recovery key available'
                        : 'Enabled · Recovery key used'
                    : 'Protect sign-in with a one-time code.',
                btn(
                    profile.factorEnabled ? 'disableFactor' : 'enableFactor',
                    profile.factorEnabled ? 'Disable' : 'Set up',
                ),
            ),
        );
    }
    function billing() {
        const c = org.companyPreferences;
        return (
            title('Billing', org.name, owner() ? btn('company', 'Billing details') : '') +
            section(
                'Billing profile',
                c?.recipient
                    ? row(c.recipient, c.billingEmail) + row('Billing address', c.address)
                    : '<p>No billing recipient saved.</p>',
            ) +
            JobBudget.slot() +
            section(
                'Payment methods',
                '<p>Online payments are unavailable. No payment information is collected.</p>',
            ) +
            section('Invoices', '<p>No invoices issued.</p>') +
            section('Payment history', '<p>No payments recorded.</p>')
        );
    }
    function settings() {
        const days = org.companyPreferences?.retention || 90;
        return (
            title('Settings', org.name) +
            section(
                'Work profile',
                row(
                    profile.jobTitle || profile.name,
                    prefs().duties || 'Add your responsibilities and tools.',
                    btn('personal', 'Edit preferences'),
                ),
            ) +
            section(
                'Workspace tour',
                row('Explore Loreact', 'Follow the supplier workflow.', btn('tour', 'Start tour', '0')),
            ) +
            (owner()
                ? section(
                      'Data retention',
                      row(
                          'Archived documents',
                          days + ' days before manual removal becomes available. No automatic deletion.',
                          btn('retention', 'Manage'),
                      ),
                  )
                : '') +
            section(
                'File exchange',
                row(
                    'CSV, XLSX and JSON',
                    'Export accepted records for spreadsheet or ERP import.',
                    btn('go', 'Data exports', 'Data exports'),
                ) + row('Supplier files', 'CSV, XLSX and selectable PDF tables.', btn('go', 'Jobs', 'Jobs')),
            )
        );
    }
    function events() {
        return org.items
            .filter((i) => i.kind !== 'task' || i.assignee === profile.id)
            .map((i) => ({
                id: i.id,
                title: i.title,
                kind: i.kind,
                at: Math.max(
                    i.created,
                    i.updated || 0,
                    i.completed || 0,
                    i.acceptedAt || 0,
                    i.history?.at(-1)?.at || 0,
                ),
                message: (i.kind === 'job' ? status(i) : i.state || 'Recorded') + ' · ' + i.kind,
            }))
            .sort((a, b) => b.at - a.at);
    }
    function notifications() {
        return (
            title(
                'Notifications',
                'Latest activity for work you can access.',
                events().some((i) => i.at > (prefs().seen || 0)) ? btn('seen', 'Mark all read') : '',
            ) +
            ReviewDesk.slot('alerts') +
            section(
                'Other activity',
                events()
                    .map((i) =>
                        row(
                            i.title,
                            i.message + ' · ' + time(i.at),
                            (i.at > (prefs().seen || 0) ? tag('New') : '') +
                                (i.kind === 'job'
                                    ? btn('inspect', 'Open', i.id)
                                    : btn(
                                          'go',
                                          'Open',
                                          {
                                              task: 'Tasks',
                                              rule: 'Rules',
                                              meeting: 'Interviews',
                                              interview: 'Interviews',
                                          }[i.kind],
                                      )),
                        ),
                    )
                    .join('') || '<p>No updates yet.</p>',
            )
        );
    }
    function audit() {
        return (
            title('Audit log', 'Latest 100 organization changes.') +
            section(
                '',
                org.audit
                    .map((a) =>
                        row(
                            a.event,
                            label(a.actor) + ' · ' + time(a.created),
                            a.target ? tag(person(a.target)?.name || byId(a.target)?.title || a.target) : '',
                        ),
                    )
                    .join(''),
            )
        );
    }
    const views = {
        Inbox: review,
        Results: results,
        'Test & validation': tests,
        Settings: settings,
        Notifications: notifications,
        Billing: billing,
        'Audit log': audit,
        'Data exports': () =>
            title('Data exports', 'Download accepted jobs or search your manual imports.') +
            ResultDesk.slot(true) +
            '<div class="dx" id="records"></div>',
    };
    let prior = null;
    function mount() {
        if (!org) return;
        sound.configure({ notices: prefs().notices !== false, meetings: prefs().meetings !== false });
        const current = { org: org.id, version: org.version };
        if (
            prior?.org === current.org &&
            prior.version < current.version &&
            events().some((i) => i.at > (prefs().seen || 0))
        )
            sound.play('notice');
        prior = current;
        if ($('records'))
            LoreactDelivery.mount(
                $('records'),
                items('job').filter(eligible),
                (id) => run(() => act('inspect', id)),
                authorize,
            );
    }
    async function authorize() {
        const key = org.id,
            version = org.version;
        const latest = await api(base + '/' + key);
        if (org?.id !== key || latest.version !== version || latest.role !== org.role)
            throw Error('Workspace changed. Refresh before exporting.');
    }
    function inspect(i) {
        const h = i.history || [];
        const actions = [];
        if (!i.erased) {
            if (i.state === 'Ready') {
                if (manager()) actions.push(btn('returnJob', 'Request changes', i.id));
                actions.push(btn('cancelJob', 'Cancel job', i.id));
            }
            if (i.state === 'Changes requested')
                actions.push(btn('upload', 'Submit correction', i.id), btn('cancelJob', 'Cancel job', i.id));
            if (eligible(i)) {
                actions.push(btn('export', 'Download JSON', i.id), btn('dispute', 'Open dispute', i.id));
            }
            if (i.hold) {
                if (manager() && !i.reply) actions.push(btn('respond', 'Propose resolution', i.id));
                if (i.reply && (profile.id === i.openedBy || (owner() && !person(i.openedBy))))
                    actions.push(btn('closeCase', 'Confirm resolution', i.id));
            }
            if (
                manager() &&
                !i.hold &&
                !i.archived &&
                ['Accepted', 'Superseded', 'Cancelled'].includes(i.state)
            )
                actions.push(btn('archive', 'Archive', i.id));
            if (
                owner() &&
                i.archived &&
                !i.hold &&
                directory.serverTime >= i.archived + (org.companyPreferences?.retention || 90) * 86400
            )
                actions.push(btn('erase', 'Remove contents', i.id, 'danger'));
        }
        ask(
            i.title,
            '<p>' +
                esc(i.ruleTitle) +
                ' · ' +
                esc(status(i)) +
                '</p>' +
                (i.hold ? '<p>Exports paused during dispute review.</p>' : '') +
                (i.erased
                    ? '<p>Contents removed under the retention policy.</p>'
                    : table(i.rows, i.sourceRows) +
                      '<details class="f-source"><summary>Source mapping</summary>' +
                      Object.entries(i.columns || {})
                          .map(([k, v]) => row(docs.labels[k], v))
                          .join('') +
                      '</details>') +
                h
                    .map((e) => row(caption[e.action] || format(e.action), time(e.at) + ' · ' + e.reason))
                    .join('') +
                '<div class="actions">' +
                actions.join('') +
                '</div>',
            i.state === 'Ready' && manager() ? 'Accept records' : '',
            () => change('accept', { item: i.id }),
        );
    }
    function tour(index) {
        const steps = [
            ['Overview', 'Start here to see your unfinished work.'],
            ['Interviews', 'Record the checks your experts use.'],
            ['Rules', 'Check required fields and approved rules.'],
            ['Jobs', 'Map supplier columns and submit records.'],
            ['Inbox', 'Follow requests for changes and disputes.'],
            ['Results', 'Open accepted jobs and export your records.'],
        ].filter(([n]) => n !== 'Interviews' || expert());
        const [name, copy] = steps[index];
        render(name);
        ask(
            name,
            '<p>' + copy + '</p><p>Step ' + (index + 1) + ' of ' + steps.length + '</p>',
            index === steps.length - 1 ? 'Finish' : 'Next',
            () => {
                if (index === steps.length - 1) {
                    pop.close();
                    return render('Overview');
                }
                tour(index + 1);
            },
        );
    }
    function personal() {
        const p = prefs();
        ask(
            'Work preferences',
            input('duties', 'Responsibilities', p.duties || '', 'maxlength="800"') +
                input('tools', 'Tools you use', p.tools || '') +
                ['notices', 'meetings']
                    .map(
                        (k) =>
                            `<label class="check"><input name="${k}" type="checkbox" ${p[k] === false ? '' : 'checked'}>${k === 'notices' ? 'Notification sounds' : 'Meeting sounds'}</label>`,
                    )
                    .join(''),
            'Save preferences',
            (v) =>
                change('personal', { ...v, notices: !!v.notices, meetings: !!v.meetings, seen: p.seen || 0 }),
        );
    }
    function company() {
        const c = org.companyPreferences || {};
        ask(
            'Billing details',
            input('recipient', 'Billing recipient', c.recipient || org.name) +
                input(
                    'billingEmail',
                    'Billing email',
                    c.billingEmail || profile.email,
                    'type="email" maxlength="254"',
                ) +
                input('address', 'Billing address', c.address || '', 'maxlength="800"'),
            'Save changes',
            (v) => change('companyPreferences', { ...v, retention: c.retention || 90 }),
        );
    }
    function retention() {
        ask(
            'Archive retention',
            select(
                'retention',
                'Minimum retention period',
                [30, 90, 180, 365].map((d) => [d, d + ' days']),
                org.companyPreferences?.retention || 90,
            ) +
                '<p>This applies to all archived documents, including earlier archives. Only the owner can remove content after this period.</p>',
            'Save changes',
            (v) => change('retention', { retention: Number(v.retention) }),
        );
    }
    function interviewRoom(meeting, step = 0, answers = []) {
        if (!step && !answers.length) sound.play('join');
        ask(
            meeting.title,
            `<div class="f-stage"><img src="/assets/symbol-light.png" alt=""><strong>Guided interview</strong><span>Written responses · ${step + 1} of 3</span></div>` +
                note('answer', questions[step]) +
                '<p>Only submitted answers are saved. Closing discards unsaved responses.</p>' +
                (step ? btn('previous', 'Previous question') : ''),
            step === 2 ? 'Submit interview' : 'Next question',
            async (v) => {
                answers[step] = v.answer;
                if (step === 2)
                    return change(
                        'finishMeeting',
                        { item: meeting.id, answers },
                        'Interview saved.',
                        'Interviews',
                    );
                interviewRoom(meeting, step + 1, answers);
            },
        );
        const field = pop.querySelector('textarea');
        field.value = answers[step] || '';
        const back = pop.querySelector('[data-do=previous]');
        if (back)
            back.onclick = (e) => {
                e.stopPropagation();
                answers[step] = field.value;
                interviewRoom(meeting, step - 1, answers);
            };
        if (!step && !answers.length)
            pop.addEventListener('close', () => sound.play('leave'), { once: true });
    }
    async function perform(action, id, i) {
        switch (action) {
            case 'tour':
                return tour(+id);
            case 'personal':
                return personal();
            case 'company':
                return company();
            case 'retention':
                return retention();
            case 'seen':
                return change('seen', { through: directory.serverTime }, 'Notifications marked as read.');
            case 'export':
                await authorize();
                if (eligible(i)) download(i);
                return;
            case 'inspect':
                return inspect(i);
            case 'enableFactor':
                return ask('Set up authenticator', challenge(), 'Continue', async (v) => {
                    const setup = await api('/account/factor/setup', v);
                    ask(
                        'Connect authenticator',
                        '<p>In your authenticator app, add a time-based account using this private setup key. Setup expires in ten minutes.</p><code class="f-secret">' +
                            esc(setup.secret) +
                            '</code>' +
                            input(
                                'factorCode',
                                'Six-digit code',
                                '',
                                'inputmode="numeric" pattern="[0-9]{6}"',
                            ),
                        'Verify',
                        async (code) => {
                            const result = await api('/account/factor/confirm', code);
                            profile.factorEnabled = true;
                            profile.recoveryAvailable = true;
                            render('Security');
                            ask(
                                'Save your recovery key',
                                '<p>Store this single-use key offline. You will only see it once.</p><code class="f-secret">' +
                                    esc(result.recovery) +
                                    '</code>',
                            );
                        },
                    );
                });
            case 'disableFactor':
                return ask('Disable two-step verification', challenge() + pin(), 'Disable', async (v) => {
                    await api('/account/factor/disable', v);
                    pop.close();
                    await load();
                });
            case 'scenario':
                return ask(
                    'Test ' + i.title,
                    '<p>Select fields present in a supplier row.</p>' +
                        docs.fields
                            .map(
                                (k) =>
                                    `<label class="check"><input name="fields" type="checkbox" value="${k}" ${['sku', 'name'].includes(k) ? 'checked' : ''}>${docs.labels[k]}</label>`,
                            )
                            .join('') +
                        select('expected', 'Expected decision', [
                            ['Pass', 'Pass'],
                            ['Review', 'Review'],
                        ]),
                    'Run test',
                    (v, d) =>
                        change(
                            'scenario',
                            { item: id, fields: d.getAll('fields'), expected: v.expected },
                            'Scenario evaluated.',
                        ),
                );
            case 'revision':
                return ask(
                    'New revision',
                    input('title', 'Rule name', i.title) +
                        docs.fields
                            .slice(2)
                            .map(
                                (k) =>
                                    `<label class="check"><input type="checkbox" name="required" value="${k}" ${i.required.includes(k) ? 'checked' : ''}>${docs.labels[k]}</label>`,
                            )
                            .join('') +
                        '<p>Approval retires the previous version. Existing jobs keep their original requirements.</p>',
                    'Save draft',
                    (v, d) =>
                        change('rule', {
                            previous: id,
                            title: v.title,
                            required: d.getAll('required'),
                            interview: i.interview,
                        }),
                );
            case 'schedule':
                return ask(
                    'Schedule an interview',
                    input('title', 'Process') +
                        select(
                            'assignee',
                            'Expert',
                            org.members
                                .filter((m) => m.role !== 'Employee' && (manager() || m.id === profile.id))
                                .map((m) => [m.id, m.name]),
                        ) +
                        input('starts', 'Start time on this device', '', 'type="datetime-local"'),
                    'Schedule',
                    (v) => change('meeting', { ...v, starts: Math.floor(Date.parse(v.starts) / 1000) }),
                );
            case 'begin':
                await change('resumeMeeting', { item: id }, 'Interview started.');
                return interviewRoom(i);
            case 'transcript':
                return LoreactDelivery.save(
                    'interview-' + id + '.txt',
                    [
                        i.title,
                        label(i.author),
                        time(i.completed || i.created),
                        ...questions.flatMap((q, k) => [q, i.answers[k]]),
                    ].join('\n\n'),
                    'text/plain',
                );
            case 'cancelMeeting':
            case 'cancelJob':
            case 'archive':
                return confirmChange(
                    action === 'archive' ? 'Archive this job?' : 'Cancel this item?',
                    i.title,
                    action,
                    { item: id },
                );
            case 'erase':
                return ask(
                    'Remove archived records?',
                    '<p>This permanently removes the mapped rows, title, source references and discussion. Only aggregate counts and audit metadata remain.</p>' +
                        input('check', 'Type REMOVE', '', 'pattern="REMOVE"'),
                    'Remove records',
                    () => change('erase', { item: id }),
                );
            case 'dispute':
            case 'respond':
            case 'returnJob':
            case 'closeCase':
                return ask(
                    {
                        dispute: 'Open dispute',
                        respond: 'Propose resolution',
                        returnJob: 'Request changes',
                        closeCase: 'Confirm resolution',
                    }[action],
                    note('reason', 'Details shared with the submitter and workspace admins') +
                        (action === 'dispute' ? '<p>Exports pause until the dispute closes.</p>' : ''),
                    'Submit',
                    (v) => change(action, { item: id, ...v }),
                );
        }
    }
    return { testSummary, status, views, mount, perform, meetings, security };
})();
