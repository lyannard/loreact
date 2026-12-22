'use strict';

const $ = (id) => document.getElementById(id);
const pop = $('pop');
const docs = window.LoreactDocuments;
const esc = (val) =>
    String(val ?? '').replace(
        /[&<>"']/g,
        (c) =>
            ({
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;',
            })[c],
    );
const icon = (key) =>
    key
        ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${window.studioIcons[key]}</svg>`
        : '';
const time = (n) => new Date(n * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
const btn = (act, label, id = '', cls = '', image = '') =>
    `<button type="button" class="${cls}" data-do="${act}" data-id="${esc(id)}">${icon(image)}${esc(label)}</button>`;
const primary = (act, label, id = '') => btn(act, label, id, 'solid', 'Plus');
const input = (name, label, value = '', attrs = 'maxlength="80"') =>
    `<label>${esc(label)}<input name="${name}" required value="${esc(value)}" ${attrs}></label>`;
const note = (name, label) =>
    `<label>${label}<textarea name="${name}" required maxlength="800"></textarea></label>`;
const option = (val, label, selected) =>
    `<option value="${esc(val)}" ${selected ? 'selected' : ''}>${esc(label)}</option>`;
const select = (name, label, opts, selected, required = true) =>
    `<label>${esc(label)}<select name="${name}" ${required ? 'required' : ''}>${opts.map(([k, v]) => option(k, v, k === selected)).join('')}</select></label>`;
const section = (heading, body) => `<section>${heading ? `<h2>${esc(heading)}</h2>` : ''}${body}</section>`;
const row = (label, sub, controls = '') =>
    `<div class="row"><div><b>${esc(label)}</b><small>${esc(sub)}</small></div><div class="actions">${controls}</div></div>`;
const tag = (value) =>
    `<span class="tag ${['Done', 'Active', 'Accepted'].includes(value) ? 'good' : ''}">${esc(value)}</span>`;
const title = (label, copy, controls = '') =>
    `<div class="heading"><div><h1>${esc(label)}</h1><p>${esc(copy)}</p></div>${controls}</div>`;
const questions = [
    'What decision do you make when a catalog arrives?',
    'What evidence do you check?',
    'When should a person review the record?',
];
let profile,
    csrf,
    directory,
    org,
    page,
    timer,
    expiry,
    busy = false;
const owner = () => org?.role === 'Owner';
const manager = () => owner() || org?.role === 'Admin';
const expert = () => manager() || org?.role === 'Expert';
const items = (kind) => org.items.filter((x) => x.kind === kind);
const byId = (id) => org.items.find((x) => x.id === id);
const person = (id) => org.members.find((x) => x.id === id);
const label = (id) => person(id)?.name || 'Former member';
const pendingRevision = (id) => items('rule').some((r) => r.state === 'Draft' && r.previous === id);
const tested = (r) => r.tests?.some((t) => t.automatic) && r.tests.every((t) => t.actual === t.expected);
const active = () => items('rule').filter((x) => x.state === 'Active');
const base = '/workspaces';

async function api(path, body, method = body ? 'POST' : 'GET') {
    const write =
        method === 'POST' &&
        !path.endsWith('/invitations/send') &&
        (path === base || path.startsWith(base + '/') || path === '/operations/result-cases');
    const headers = body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf } : {};
    if (write) headers['Idempotency-Key'] = crypto.randomUUID();
    const send = () =>
        fetch('/api/v1' + path, {
            credentials: 'same-origin',
            cache: 'no-store',
            method,
            headers,
            body: body ? JSON.stringify(body) : undefined,
        });
    // Retry a dropped connection once with the exact same command and operation key.
    let res;
    try {
        res = await send();
    } catch (error) {
        if (!write) throw error;
        try {
            res = await send();
        } catch {
            throw Error('Connection lost. Refresh the workspace to check whether the change was saved.');
        }
    }
    const data = await res.json().catch(() => {
        throw Error('The server returned an unexpected response. Refresh to check your latest changes.');
    });
    if (!res.ok) {
        if (res.status === 401 && ['session_required', 'session_expired', 'workspace'].includes(data.code))
            location.replace('/login.html');
        if (res.status === 404 && path.startsWith(base + '/')) location.replace('/workspace.html');
        throw Object.assign(Error(data.message || 'Unable to complete this request.'), {
            code: data.code,
            status: res.status,
        });
    }
    return data;
}

function tell(text) {
    clearTimeout(timer);
    $('notice').textContent = text;
    timer = setTimeout(() => ($('notice').textContent = ''), 5000);
}

function menu(open) {
    document.body.classList.toggle('open', open);
    $('menu').setAttribute('aria-expanded', String(open));
    $('menu').textContent = open ? 'Close' : 'Menu';
    $('view').inert = open && innerWidth <= 760;
    if ($('view').inert) $('rail').querySelector('select,button')?.focus();
}

async function load(next = page, key = org?.id) {
    const account = await api('/account');
    if (profile && profile.id !== account.profile.id) return location.reload();
    profile = account.profile;
    csrf = account.csrfToken;
    if (account.googleEnabled) window.enableGoogleConfirmation(() => api('/account/reauth', {}), tell);
    document.documentElement.dataset.theme = profile.theme;
    if (profile.policyRequired || profile.deletionRequestedAt) return location.replace('/dashboard.html');
    directory = await api(base);
    clearTimeout(expiry);
    const session = directory.sessions.find((s) => s.current);
    if (session && directory.serverTime) {
        expiry = setTimeout(
            () => location.replace('/login.html'),
            Math.max(0, session.expires - directory.serverTime) * 1000,
        );
    }
    const list = directory.organizations;
    // Only use an opaque preference after checking current server membership.
    const preference = 'lr-workspace-' + profile.id;
    try {
        key ??= localStorage.getItem(preference);
    } catch {}
    const choice = list.find((x) => x.id === key) || list[0];
    org = choice ? await api(base + '/' + choice.id) : null;
    try {
        if (org) localStorage.setItem(preference, org.id);
        else localStorage.removeItem(preference);
    } catch {}
    render(next);
    if (org?.onboarding && !pop.open) workSetup();
}

function render(next) {
    menu(false);
    const routes = org
        ? [
              ['Overview', 'Layers'],
              ...(manager() ? [['Analytics', 'ReportBars']] : []),
              ['Inbox', 'Mail'],
              ['Notifications', 'AudioLines'],
              ['Tasks', 'ListChecks'],
              ...(directory.documents ? [['Documents', 'FolderOpen']] : []),
              ['Jobs', 'Files'],

              ['Results', 'Package'],
              ['Data exports', 'Download'],
              ...(expert() ? [['Interviews', 'Headphones']] : []),
              ['Rules', 'BookOpen'],
              ...(expert() ? [['Test & validation', 'ListChecks']] : []),
              ...(manager()
                  ? [
                        ['Billing', 'BriefcaseBusiness'],
                        ['Audit log', 'Clock3'],
                    ]
                  : []),
              ['Settings', 'Settings'],
              ['People', 'Users'],
              ['Organization', 'Building2'],
          ]
        : [['Get started', 'Building2']];
    if (manager()) routes.push(['Support', 'CircleHelp']);
    routes.push(['Security', 'ShieldCheck']);
    if (directory.staff) routes.push(['Staff console', 'Monitor']);
    page = routes.some(([key]) => key === next) ? next : routes[0][0];
    document.title = page + ' | Loreact';
    $('crumb').textContent = org ? org.name + ' / ' + page : 'Loreact / ' + page;
    $('rail').innerHTML =
        `<div class="brand"><img width="27" alt="" src="/assets/symbol${profile.theme === 'dark' ? '-light' : ''}.png">Loreact</div>
        ${
            org
                ? `<select id="switcher" aria-label="Switch organization">${directory.organizations.map((x) => option(x.id, x.name, org.id === x.id)).join('')}</select>
        ${btn('add', 'Create or join', '', '', 'Plus')}`
                : ''
        }
        ${org ? btn('search', 'Search workspace', '', 'f-search', 'Search') : ''}
        <nav>${routes.map(([name, key]) => `${['Interviews', 'People'].includes(name) ? '<span class="f-divider">' + (name === 'People' ? 'Administration' : 'Knowledge') + '</span>' : ''}<button data-do="go" data-id="${name}" ${name === page ? 'aria-current="page"' : ''}>${icon(key)}${name}</button>`).join('')}</nav>
        <footer><small>${esc(profile.email)}${org ? ' · ' + org.role : ''}</small>
        <a href="/dashboard.html">${icon('Settings')}Account settings</a>${btn('logout', 'Sign out', '', '', 'ArrowLeft')}</footer>`;
    if ($('switcher')) $('switcher').onchange = (event) => run(() => load('Overview', event.target.value));
    const reporting = () =>
        title(page, page === 'Staff console' ? 'Loreact operations' : org.name) +
        '<div id="reports" class="lr-report"></div>';
    const routesView = {
        ...Flow8.views,
        Analytics: reporting,
        Support: reporting,
        'Staff console': reporting,
        Overview: overview,

        Tasks: tasks,
        Documents: Sources.view,
        Jobs: jobs,
        Interviews: interviews,
        Rules: rules,
        People: people,
        Organization: organization,
        Security: security,
        'Get started': start,
    };
    $('view').innerHTML = routesView[page]();
    Flow8.mount();
    ReviewDesk.mount();
    if ($('expertDesk')) ExpertDesk.list();
    if ($('budgetDesk')) JobBudget.list();
    if ($('resultDesk')) ResultDesk.list();
    if (page === 'Documents') Sources.list();
    if (page === 'Analytics') {
        LoreactInsights.mount($('reports'), {
            snapshot: org,
            now: directory.serverTime * 1000,
            open: (type, id) => (type === 'job' ? run(() => act('inspect', id)) : render(id)),
        });
    }
    if (page === 'Support' || page === 'Staff console') {
        const staff = page === 'Staff console';
        const ctx = org;
        const path = ctx ? base + '/' + ctx.id + '/support' : '';
        if (staff) $('crumb').textContent = 'Loreact / Staff console';
        LoreactOperations.mount($('reports'), {
            staff,
            local: false,
            resultCases: staff ? ResultDesk.staffList : null,
            clearCases: () => { if ($('resultCaseForm')) { pop.close(); pop.replaceChildren(); } },
            list: ({ page, state, reference }) =>
                staff
                    ? api('/operations?' + new URLSearchParams({ page, state, reference }))
                    : api(path + '?page=' + page),
            unlock: (password) => api('/operations/unlock', { password }),
            lock: () => api('/operations/lock', {}),
            submit: async (category) => {
                const version = ctx.version;
                await api(path, { category, version });
                ctx.version = version + 1;
                if (org === ctx) tell('Request submitted.');
            },
            update: (id, body) => api('/operations/cases/' + encodeURIComponent(id), body),
        });
    }
    $('view').focus({ preventScroll: true });
    scrollTo(0, 0);
}

function start() {
    if (!profile.name || !profile.jobTitle) {
        const name = !profile.name;
        return (
            title(name ? 'What should we call you?' : 'What is your position?', profile.email) +
            section(
                '',
                input(name ? 'name' : 'jobTitle', name ? 'Full name' : 'Job title') +
                    btn('profile', 'Continue', '', 'solid'),
            )
        );
    }
    return (
        title('Welcome, ' + profile.name, 'Choose how you want to work with your team.') +
        `<div class="grid">${section('Create an organization', '<p>Set up a workspace for your company and manage access.</p>' + btn('create', 'Create organization', '', 'solid'))}
        ${section('Join a team', '<p>Use the email your administrator invited and your six-digit code.</p>' + btn('join', 'Enter code'))}</div>`
    );
}

function overview() {
    const mine = items('task').filter((t) => t.assignee === profile.id && t.state === 'Open');
    const pending = items('rule').filter((r) => r.state === 'Draft');
    const next = active().length
        ? [
              'Import a supplier file',
              'Map the columns and check each record against an approved rule.',
              'Jobs',
          ]
        : pending.length
          ? [
                'Review the proposed requirements',
                'An administrator can activate a rule after checking the interview.',
                'Rules',
            ]
          : expert() && items('interview').length
            ? ['Define a rule', 'Choose which fields each supplier must provide.', 'Rules']
            : expert()
              ? [
                    'Capture your review process',
                    'Record how you check a supplier catalog. Your team can use your answers to define a rule.',
                    'Interviews',
                ]
              : [
                    'Review your assigned work',
                    'You can import a supplier file once a rule is active.',
                    'Tasks',
                ];
    return (
        title(
            org.name,
            org.industry + ' · ' + org.role,
            org.onboarding ? btn('continueSetup', 'Finish setup') : btn('tour', 'Take tour', '0'),
        ) +
        section(
            next[0],
            `<p>${next[1]}</p>` + btn('go', 'Open ' + next[2].toLowerCase(), next[2], 'solid', 'ArrowRight'),
        ) +
        section('My open tasks', mine.map(taskRow).join('') || '<p>You’re up to date.</p>') +
        section(
            'Workspace',
            row(
                'People',
                org.members.length + (org.members.length === 1 ? ' member' : ' members'),
                btn('go', 'View people', 'People'),
            ) + row('Active rules', active().length + ' available', btn('go', 'View rules', 'Rules')),
        )
    );
}

function people() {
    const canManage = (m) => owner() || (manager() && !['Admin', 'Owner'].includes(m.role));
    return (
        title('People', org.name, manager() && !org.locked ? primary('invite', 'Invite member') : '') +
        section(
            'Members',
            org.members
                .map((m) =>
                    row(
                        m.name + (m.id === profile.id ? ' (you)' : ''),
                        m.email || '',
                        tag(m.role) +
                            (canManage(m) && m.id !== profile.id ? btn('manage', 'Manage', m.id) : ''),
                    ),
                )
                .join(''),
        ) +
        (manager()
            ? section(
                  'Invitations',
                  org.invitations
                      .map((i) =>
                          row(
                              i.email,
                              i.role +
                                  ' · ' +
                                  (Date.now() >= i.expires * 1000 ? 'Expired' : 'Expires ' + time(i.expires)),
                              owner() || i.role !== 'Admin'
                                  ? (!org.locked && Date.now() < i.expires * 1000
                                        ? (org.invitationMail
                                              ? btn('emailInvite', 'Send email', i.email)
                                              : '') + btn('shareInvite', 'Share', i.email)
                                        : '') +
                                        (!org.locked ? btn('renewInvite', 'Renew', i.email) : '') +
                                        btn('revoke', 'Revoke', i.email)
                                  : '',
                          ),
                      )
                      .join('') || '<p>No pending invitations.</p>',
              )
            : '') +
        section(
            'Permissions',
            row('Owner', 'Manage the organization, control invitations and transfer ownership.') +
                row('Admin', 'Manage employees and experts, approve rules, review jobs and assign tasks.') +
                row('Expert', 'Record interviews, propose rules, import files and complete assigned work.') +
                row('Employee', 'Use active rules, review your own imports and complete assigned tasks.'),
        )
    );
}

function organization() {
    return (
        title('Organization', org.name, owner() ? btn('edit', 'Edit details') : '') +
        section(
            'Details',
            row('Industry', org.industry) + row('Owner', org.members.find((m) => m.role === 'Owner').name),
        ) +
        (manager()
            ? section(
                  'Joining',
                  row(
                      'Organization code',
                      'Share privately with invited people only.',
                      `<b class="code">${org.code}</b>` + btn('copy', 'Copy'),
                  ) +
                      row(
                          org.locked ? 'Joining paused' : 'Joining enabled',
                          'Only invited email addresses can join. Invitations last seven days.',
                          owner() ? btn('lock', org.locked ? 'Resume joining' : 'Pause joining') : '',
                      ) +
                      (owner()
                          ? row(
                                'Replace code',
                                'Cancels all pending invitations.',
                                btn('rotate', 'Replace code'),
                            )
                          : ''),
              )
            : '') +
        (owner()
            ? section(
                  'Ownership',
                  row(
                      'Transfer ownership',
                      'Only an existing administrator can become the owner.',
                      btn('transfer', 'Transfer'),
                  ),
              )
            : section(
                  'Membership',
                  row(
                      'Leave organization',
                      'Open tasks will return to the owner.',
                      btn('leave', 'Leave', '', 'danger'),
                  ),
              ))
    );
}

function security() {
    return (
        title('Security', profile.email) +
        Flow8.security() +
        section(
            'Account',
            row('Email verified', profile.email, tag('Verified')) +
                row(
                    'Password',
                    'Changing your password signs you out everywhere.',
                    '<a href="/dashboard.html#currentPassword">Change password</a>',
                ),
        ) +
        section(
            'Active sessions',
            directory.sessions
                .map((s) => row(s.current ? 'This session' : 'Other session', 'Expires ' + time(s.expires)))
                .join('') +
                (directory.sessions.length > 1 ? btn('revokeSessions', 'Sign out other sessions') : ''),
        ) +
        (manager() ? btn('go', 'View audit log', 'Audit log') : '')
    );
}

function taskRow(t) {
    return row(
        t.title,
        label(t.assignee) +
            ' · ' +
            (t.priority || 'Normal') +
            (t.due ? ' · Due ' + t.due : '') +
            ' · ' +
            t.details,
        tag(t.state) +
            (manager() && t.state === 'Open' ? btn('task', 'Edit', t.id) : '') +
            btn(t.state === 'Done' ? 'reopen' : 'complete', t.state === 'Done' ? 'Reopen' : 'Complete', t.id),
    );
}

function tasks() {
    return (
        title(
            'Tasks',
            manager() ? 'Team assignments' : 'Your assignments',
            manager() ? primary('task', 'New task') : '',
        ) + ReviewDesk.slot('tasks') + section('Other tasks', items('task').map(taskRow).join('') || '<p>No tasks assigned yet.</p>')
    );
}

function interviews() {
    return (
        title(
            'Interviews',
            'Document how an expert checks supplier records.',
            '<div class="actions">' +
                btn('interview', 'Written notes') + primary('k-new', 'New interview') +
                '</div>',
        ) +
        section('Expert sessions',ExpertDesk.slot()) +
        (items('meeting').length?Flow8.meetings():'') +
        section(
            'Written notes',
            items('interview')
                .map((i) =>
                    row(
                        i.title,
                        label(i.author) + ' · ' + time(i.completed || i.created),
                        btn('read', 'Read answers', i.id) + btn('transcript', 'Download transcript', i.id),
                    ),
                )
                .join('') || '<p>No manual notes saved.</p>',
        )
    );
}

function rules() {
    return (
        title(
            'Rules',
            'SKU and component name are always required.',
            expert() ? (items('interview').length?btn('rule','Manual rule') : btn('go','Interviews','Interviews')) : '',
        ) +
        section('Executable rules',ExpertDesk.slot()) +
        section(
            'Manual checks',
            items('rule')
                .map((r) =>
                    row(
                        r.title,
                        r.required.map((k) => docs.labels[k]).join(', '),
                        tag(r.state) +
                            tag('v' + (r.revision || 1)) +
                            (expert() && r.state === 'Active' && !pendingRevision(r.id)
                                ? btn('revision', 'Revise', r.id)
                                : '') +
                            (expert() ? btn('read', 'Source', r.interview) : '') +
                            (expert() && ['Withdrawn', 'Retired'].includes(r.state) && r.tests?.length
                                ? btn('history', 'Test history', r.id)
                                : '') +
                            (r.state === 'Draft' && (manager() || r.author === profile.id)
                                ? btn('editRule', 'Edit', r.id)
                                : '') +
                            (r.state === 'Draft' && expert()
                                ? btn('go', 'View checks', 'Test & validation')
                                : '') +
                            (r.state === 'Draft' && (manager() || r.author === profile.id)
                                ? btn('withdraw', 'Withdraw', r.id)
                                : '') +
                            ((manager() ||
                                (org.role === 'Expert' && org.permissions?.includes('approval'))) &&
                            r.state === 'Draft' &&
                            tested(r)
                                ? btn('approve', 'Approve', r.id, 'solid')
                                : '') +
                            (manager() && r.state === 'Active' && !pendingRevision(r.id)
                                ? btn('retire', 'Retire', r.id)
                                : ''),
                    ),
                )
                .join('') || '<p>No manual checks saved.</p>',
        )
    );
}

function jobs() {
    return (
        title(
            'Jobs',
            manager() ? 'Review supplier records before accepting them.' : 'Your supplier imports',
            primary('upload', 'Manual import'),
        ) +
        JobBudget.slot() +
        section('Document evaluations',ExpertDesk.slot()) +
        section(
            'Manual imports',
            items('job')
                .filter((j) => !j.archived)
                .map((j) =>
                    row(
                        j.title,
                        j.ruleTitle +
                            ' · ' +
                            (j.total ?? j.rows.length) +
                            ((j.total ?? j.rows.length) === 1 ? ' record · ' : ' records · ') +
                            time(j.created),
                        tag(Flow8.status(j)) + btn('inspect', 'View', j.id),
                    ),
                )
                .join('') || '<p>No documents imported yet.</p>',
        )
    );
}

async function run(fn) {
    if (busy) return;
    busy = true;
    if ($('expertDesk')) $('expertDesk').inert = true;
    const button = pop.querySelector('[type=submit]');
    if (button) button.disabled = true;
    try {
        await fn();
    } catch (error) {
        const message = error.message || 'Connection interrupted. Refresh before trying again.';
        if (!directory) $('view').textContent = 'Unable to open your workspace. Refresh to try again.';
        if (pop.open) pop.querySelector('.error').textContent = message;
        else tell(message);
        if ($('switcher') && org) $('switcher').value = org.id;
    } finally {
        busy = false;
        if ($('expertDesk')) $('expertDesk').inert = false;
        if (button) button.disabled = false;
    }
}

function ask(heading, fields, submit, fn) {
    pop.innerHTML = `<form><h2 id="prompt">${esc(heading)}</h2>${fields}
        <p class="error" role="alert"></p><div class="actions">${btn('close', submit === 'Start tour' ? 'Skip tour' : submit ? 'Cancel' : 'Close')}
        ${submit ? `<button class="solid" type="submit">${esc(submit)}</button>` : ''}</div></form>`;
    if (!pop.open) pop.showModal();
    pop.scrollTop = 0;
    if (pop.querySelector('.result-panel')) {
        const title = pop.querySelector('#prompt');
        title.tabIndex = -1;
        title.focus({ preventScroll: true });
    } else {
        pop.querySelector('input,textarea,select,button')?.focus();
    }
    pop.querySelector('form').onsubmit = (event) => {
        event.preventDefault();
        if (!submit) return;
        const data = new FormData(event.target);
        run(() => fn(Object.fromEntries(data), data));
    };
}

async function change(action, payload = {}, message = 'Changes saved.', next = page) {
    const body = { action, version: org.version, ...payload };
    if (new TextEncoder().encode(JSON.stringify(body)).length > 262144)
        throw Error('The mapped data exceeds 256 KB. Split the document into smaller files.');
    await api(base + '/' + org.id, body);
    pop.close();
    try {
        await load(next);
    } catch (error) {
        $('view').textContent = 'Your changes were saved. Refresh to reload this workspace.';
        throw Error('Saved. Refresh to continue.');
    }
    tell(message);
}

const confirmChange = (heading, copy, action, payload = {}, button = 'Confirm') =>
    ask(heading, `<p>${esc(copy)}</p>`, button, () => change(action, payload));
const roles = (selected) =>
    select(
        'role',
        'Role',
        (owner() ? ['Employee', 'Expert', 'Admin'] : ['Employee', 'Expert']).map((x) => [x, x]),
        selected,
    );
const options = (list) => list.map((x) => [x.id, x.title]);
const linkTo = (name, message) =>
    ask(name, `<p>${esc(message)}</p>` + btn('go', 'Open ' + name.toLowerCase(), name));

async function openOrg(path, values) {
    const result = await api(path, values);
    pop.close();
    await load('Overview', result.id);
}

function workSetup() {
    const p = org.personal;
    const save =
        (field) =>
        ({ value }) =>
            change('setupStep', { field, value }, 'Saved.');
    if (!p.size) {
        const sizes = ['1–10', '11–50', '51–200', '201–500', '501+', 'Unknown'];
        return ask(
            'How many people work at ' + org.name + '?',
            select('value', 'Company size', [['', 'Choose a range'], ...sizes.map((x) => [x, x])], ''),
            'Continue',
            save('size'),
        );
    }
    if (!p.duties)
        return ask(
            'What are your main responsibilities?',
            note('value', 'Responsibilities'),
            'Continue',
            save('duties'),
        );
    if (!p.tools)
        return ask('Which tools do you use?', input('value', 'Work tools'), 'Continue', save('tools'));
    ask(
        'Explore your workspace',
        '<p>Take a short tour or start on your own. You can replay the tour in Settings.</p>',
        'Start tour',
        async () => {
            await change('setupStep', { field: 'tour', value: 'start' }, 'Profile saved.');
            Flow8.perform('tour', '0');
        },
    );
    pop.querySelector('[data-do=close]').dataset.do = 'skipTour';
}

function interview(step = 0, draft = {}) {
    const fields = step === 0 ? input('title', 'Process name') : note('answer', questions[step - 1]);
    ask(
        'Expert interview · ' + (step + 1) + ' of 4',
        fields,
        step === 3 ? 'Save interview' : 'Continue',
        (values) => {
            if (step === 0) draft = { title: values.title, answers: [] };
            else draft.answers[step - 1] = values.answer;
            if (step === 3) return change('interview', draft, 'Interview saved.');
            interview(step + 1, draft);
        },
    );
}

function mapping(file, sheets, rule, replaces) {
    const sheetSelect = select(
        'sheet',
        'Worksheet',
        sheets.map((s, i) => [i, s.name || 'Table ' + (i + 1)]),
        0,
    );
    ask('Map columns', sheetSelect + '<div id="mapping"></div>', 'Review records', (values) => {
        const sheet = sheets[Number(values.sheet)];
        const { rows, issues } = docs.mapRows(sheet, values, rule);
        if (issues.length) throw Error(issues[0].ref + ' · ' + issues[0].message);
        if (!rows.length || rows.length > 200) throw Error('Choose a table with 1 to 200 records.');
        const result = rows.map((r) =>
            Object.fromEntries(
                docs.fields
                    .filter((k) => values[k])
                    .map((k) => [k, String(r.fieldEvidence[k].value ?? '').trim()]),
            ),
        );
        for (const [idx, r] of result.entries()) {
            const ref = rows[idx].sourceRef;
            for (const k of rule.required)
                if (!r[k]) throw Error(ref + ' · ' + docs.labels[k] + ' is required.');
            for (const [k, v] of Object.entries(r)) {
                if (v.length > 200) throw Error(ref + ' · ' + docs.labels[k] + ' exceeds 200 characters.');
                if (!v || !['pack', 'cost', 'diameter', 'length', 'pitch'].includes(k)) continue;
                if (
                    k === 'pack'
                        ? !/^[1-9][0-9]{0,11}$/.test(v)
                        : !/^[0-9]{1,15}(?:\.[0-9]{1,10})?$/.test(v) || (k !== 'cost' && Number(v) <= 0)
                )
                    throw Error(ref + ' · Check ' + docs.labels[k] + '.');
            }
        }
        if (new Set(result.map((r) => r.sku.toLowerCase())).size !== result.length)
            throw Error('Use unique SKUs. Uppercase and lowercase count as the same SKU.');
        ask(
            'Check ' + rows.length + (rows.length === 1 ? ' record' : ' records'),
            `<p>${esc(file.name)} · ${esc(rule.title)}</p>` +
                table(
                    result,
                    rows.map((r) => r.sourceRef),
                ) +
                '<p>Mapped fields will be shared with workspace administrators. The original file stays on this device.</p>',
            'Submit for review',
            () =>
                change(
                    'import',
                    {
                        title: file.name,
                        replaces: replaces || null,
                        rows: result,
                        rule: rule.id,
                        sourceRows: rows.map((r) => String(r.sourceRef)),
                        columns: Object.fromEntries(
                            docs.fields.filter((k) => values[k]).map((k) => [k, values[k]]),
                        ),
                    },
                    'Records submitted.',
                ),
        );
    });
    const selector = pop.querySelector('select');
    selector.onchange = () => {
        const headers = sheets[Number(selector.value)].headers;
        const matches = docs.suggest(headers);
        $('mapping').innerHTML = docs.fields
            .map((k) => {
                const required = ['sku', 'name', ...rule.required].includes(k);
                return select(
                    k,
                    docs.labels[k] + (required ? '' : ' (optional)'),
                    [['', required ? 'Choose a column' : 'Skip'], ...headers.map((h) => [h, h])],
                    matches[k],
                    required,
                );
            })
            .join('');
    };
    selector.onchange();
}

function table(rows, refs = []) {
    const cols = docs.fields.filter((k) => Object.hasOwn(rows[0], k));
    return `<div class="scroll" tabindex="0"><table><thead><tr><th>Source</th>${cols.map((k) => '<th>' + esc(docs.labels[k]) + '</th>').join('')}</tr></thead>
        <tbody>${rows.map((r, index) => '<tr><td>' + esc(refs[index] || '—') + '</td>' + cols.map((k) => '<td>' + esc(r[k]) + '</td>').join('') + '</tr>').join('')}</tbody></table></div>`;
}

function download(item) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(item, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = 'Loreact-' + item.id + '.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
}

async function act(action, id) {
    if (action.startsWith('z-')) return ResultDesk.act(action, id);
    if (action.startsWith('r-')) return ReviewDesk.act(action, id);
    if (action.startsWith('b-')) return JobBudget.act(action, id);
    if (action.startsWith('k-')) return ExpertDesk.perform(action,id);
    if (action.startsWith('source-')) return Sources.act(action, id);
    const item = org && byId(id);
    switch (action) {
        case 'search': {
            ask(
                'Search workspace',
                '<input type="search" aria-label="Search workspace" placeholder="Pages, tasks and documents"><div class="f-select"></div>',
            );
            const box = pop.querySelector('input');
            box.oninput = () => {
                const q = box.value.trim().toLowerCase();
                const matches = Array.from(document.querySelectorAll('#rail nav button')).map((b) => [
                    b.dataset.id,
                    b.dataset.id,
                ]);
                for (const o of org.items) {
                    const dest = {
                        task: 'Tasks',
                        rule: 'Rules',
                        interview: 'Interviews',
                        meeting: 'Interviews',
                        job: 'inspect',
                    }[o.kind];
                    if (dest) matches.push([o.title, dest, o.id]);
                }
                pop.querySelector('.f-select').innerHTML =
                    matches
                        .filter(([name]) => name.toLowerCase().includes(q))
                        .slice(0, 16)
                        .map(([name, to, key]) =>
                            to === 'inspect' ? btn('inspect', name, key) : btn('go', name, to),
                        )
                        .join('') || '<p>No matches.</p>';
            };
            return box.oninput();
        }
        case 'skipTour':
            return change('setupStep', { field: 'tour', value: 'skip' }, 'Profile saved.');
        case 'continueSetup':
            return workSetup();
        case 'renewInvite': {
            const entry = org.invitations.find((i) => i.email === id);
            return confirmChange(
                'Renew invitation?',
                'Give ' + id + ' seven days to join.',
                'invite',
                { email: id, role: entry.role, renew: true },
                'Renew',
            );
        }
        case 'emailInvite':
            return ask(
                'Send invitation?',
                '<p>Send joining instructions to ' + esc(id) + '?</p>',
                'Send email',
                async () => {
                    await api(base + '/' + org.id + '/invitations/send', { email: id, version: org.version });
                    pop.close();
                    tell('Invitation accepted by the mail server.');
                },
            );
        case 'shareInvite': {
            const text =
                'Join ' +
                org.name +
                ' at ' +
                location.origin +
                '/signup.html using ' +
                id +
                '. Choose Join a team and enter company code ' +
                org.code +
                '.';
            ask(
                'Share invitation',
                '<p>Send these instructions privately to the invited email.</p>' +
                    '<textarea readonly aria-label="Invitation">' +
                    esc(text) +
                    '</textarea>' +
                    btn('copyInvite', 'Copy invitation'),
            );
            return;
        }
        case 'copyInvite': {
            const field = pop.querySelector('textarea');
            field.select();
            await navigator.clipboard.writeText(field.value);
            pop.close();
            return tell('Invitation copied.');
        }
        case 'go':
            pop.close();
            return render(id);
        case 'close':
            return pop.close();
        case 'logout':
            await api('/auth/logout', {});
            return location.replace('/login.html');
        case 'profile': {
            const field = $('view').querySelector('input');
            if (!field.reportValidity() || !field.value.trim()) return tell('Enter a value to continue.');
            const { name, jobTitle, theme, notifications } = profile;
            await api(
                '/account/profile',
                {
                    name,
                    jobTitle,
                    theme,
                    notifications,
                    [field.name]: field.value.trim(),
                },
                'PATCH',
            );
            return load();
        }
        case 'add':
            return ask(
                'Add organization',
                '<div class="actions">' +
                    btn('create', 'Create organization') +
                    btn('join', 'Enter code') +
                    '</div>',
            );
        case 'create':
            return ask('Create organization', input('name', 'Organization name'), 'Continue', (v) =>
                ask(
                    'Which industry are you in?',
                    input('industry', 'Industry', '', 'maxlength="80" list="industries"') +
                        '<datalist id="industries"><option>Manufacturing</option><option>Industrial distribution</option><option>Logistics</option><option>Construction</option></datalist>',
                    'Create organization',
                    (next) => openOrg(base, { ...v, ...next }),
                ),
            );
        case 'join':
            return ask(
                'Join organization',
                '<p>Use the code shared with ' +
                    esc(profile.email) +
                    '.</p>' +
                    input(
                        'code',
                        'Organization code',
                        '',
                        'inputmode="numeric" pattern="[0-9]{6}" maxlength="6"',
                    ),
                'Join',
                (v) => openOrg(base + '/join', v),
            );
        case 'edit':
            return ask(
                'Edit organization',
                input('name', 'Organization name', org.name) + input('industry', 'Industry', org.industry),
                'Save changes',
                (v) => change('settings', v),
            );
        case 'copy':
            await navigator.clipboard.writeText(org.code);
            return tell('Code copied.');
        case 'invite':
            return ask(
                'Invite a member',
                input('email', 'Work email', '', 'type="email" maxlength="254"') +
                    roles('Employee') +
                    '<p>Share code <b>' +
                    org.code +
                    '</b> privately after creating the invitation. No email is sent. Access expires in seven days if unused.</p>',
                'Create invitation',
                (v) => change('invite', v, 'Invitation created. Share code ' + org.code + ' privately.'),
            );
        case 'manage':
            return ask(
                person(id).name,
                '<p>' +
                    esc(person(id).email) +
                    '</p>' +
                    roles(person(id).role) +
                    (owner() && person(id).role === 'Expert'
                        ? btn(
                              'approvalAccess',
                              person(id).permissions?.includes('approval')
                                  ? 'Revoke rule approval'
                                  : 'Allow rule approval',
                              id,
                          )
                        : '') +
                    (owner() ? ['budget', 'finance', 'export'].map((cap) =>
                        btn(cap + 'Access', (person(id).permissions?.includes(cap) ? 'Revoke ' : 'Allow ') +
                            (cap === 'budget' ? 'budget approval' : cap === 'finance' ? 'finance review' : 'result exports'), id)
                    ).join('') : '') +
                    btn('remove', 'Remove member', id, 'danger'),
                'Save role',
                (v) => change('role', { user: id, ...v }),
            );
        case 'budgetAccess':
        case 'exportAccess':
        case 'financeAccess': {
            const capability = action.slice(0, -6);
            const enabled = !person(id).permissions?.includes(capability);
            const permission = capability === 'budget' ? 'approve reservations and cancel jobs' : capability === 'finance' ? 'accept or reject results and approve settlement' : 'download all active accepted results';
            return ask(
                (enabled ? 'Allow ' : 'Revoke ') + capability + ' access?',
                '<p>' + esc(person(id).name) + (enabled ? ' will be able to ' : ' will lose permission to ') +
                    permission + (capability === 'export' ? '.</p>' : '. This includes access to organization quotes and balances.</p>') +
                    input('password', 'Your current password', '', 'type="password" autocomplete="current-password" maxlength="128"'),
                enabled ? 'Allow access' : 'Revoke access',
                (v) => change('permission', { user: id, capability, enabled, password: v.password }),
            );
        }
        case 'approvalAccess': {
            const member = person(id);
            const enabled = !member.permissions?.includes('approval');
            return ask(
                enabled ? 'Allow rule approval?' : 'Revoke rule approval?',
                '<p>' +
                    esc(member.name) +
                    (enabled
                        ? ' will be able to activate tested rules for this organization.'
                        : ' will still be able to draft and test rules.') +
                    '</p>' +
                    input(
                        'password',
                        'Your current password',
                        '',
                        'type="password" autocomplete="current-password" maxlength="128"',
                    ),
                enabled ? 'Allow approval' : 'Revoke approval',
                (values) =>
                    change('permission', {
                        user: id,
                        capability: 'approval',
                        enabled,
                        password: values.password,
                    }),
            );
        }
        case 'remove':
            return confirmChange(
                'Remove member?',
                person(id).email + ' will lose access. Open tasks return to the owner.',
                'remove',
                { user: id },
                'Remove',
            );
        case 'revoke':
            return confirmChange(
                'Revoke invitation?',
                id + ' will no longer be able to join.',
                'revoke',
                { email: id },
                'Revoke',
            );
        case 'lock':
            return org.locked
                ? change('resume')
                : confirmChange(
                      'Pause joining?',
                      'Existing members keep access. No one can join until you resume.',
                      'pause',
                  );
        case 'rotate':
            return confirmChange(
                'Replace organization code?',
                'The old code will stop working. All pending invitations will be revoked.',
                'rotate',
                {},
                'Replace code',
            );
        case 'leave':
            return confirmChange(
                'Leave ' + org.name + '?',
                'You will need another invitation to rejoin.',
                'leave',
                {},
                'Leave',
            );
        case 'transfer': {
            const admins = org.members.filter((m) => m.role === 'Admin');
            if (!admins.length)
                return linkTo('People', 'Promote a member to Admin before transferring ownership.');
            return ask(
                'Transfer ownership',
                select(
                    'user',
                    'New owner',
                    admins.map((m) => [m.id, m.name + ' · ' + m.email]),
                ) +
                    input(
                        'password',
                        'Your current password',
                        '',
                        'type="password" autocomplete="current-password" maxlength="128"',
                    ) +
                    '<p>You will become an administrator. Only the new owner can transfer ownership back.</p>',
                'Transfer ownership',
                (v) => change('transfer', v),
            );
        }
        case 'revokeSessions':
            return ask(
                'Sign out other sessions?',
                '<p>Other browsers and devices will need to sign in again.</p>',
                'Sign out others',
                async () => {
                    await api('/account/revoke-others', {});
                    pop.close();
                    await load();
                    tell('Other sessions signed out.');
                },
            );
        case 'task':
            return ask(
                item ? 'Edit task' : 'New task',
                input('title', 'Task', item?.title) +
                    select(
                        'assignee',
                        'Assign to',
                        org.members.map((m) => [m.id, m.name + ' · ' + m.email]),
                        item?.assignee,
                    ) +
                    select(
                        'priority',
                        'Priority',
                        ['Low', 'Normal', 'High'].map((v) => [v, v]),
                        item?.priority || 'Normal',
                    ) +
                    '<label>Due date (optional)<input type="date" name="due" value="' +
                    esc(item?.due) +
                    '"></label>' +
                    '<label>Instructions<textarea name="details" required maxlength="800">' +
                    esc(item?.details) +
                    '</textarea></label>',
                item ? 'Save changes' : 'Assign task',
                (v) =>
                    change(
                        'task',
                        { ...v, due: v.due || null, edit: item?.id || null },
                        item ? 'Task updated.' : 'Task assigned.',
                    ),
            );
        case 'complete':
        case 'reopen':
            return change(action, { item: id });
        case 'interview':
            return interview();
        case 'read':
            return ask(
                item.title,
                questions.map((q, i) => section(q, '<p>' + esc(item.answers[i]) + '</p>')).join(''),
            );
        case 'editRule':
        case 'rule':
            if (!items('interview').length) return linkTo('Interviews', 'Record an interview first.');
            return ask(
                item ? 'Edit draft' : 'Propose a rule',
                input('title', 'Rule name', item?.title) +
                    (item ? '' : select('interview', 'Source interview', options(items('interview')))) +
                    '<p>Select at least one additional required field.</p>' +
                    docs.fields
                        .slice(2)
                        .map(
                            (k) =>
                                `<label class="check"><input type="checkbox" name="required" value="${k}" ${item?.required.includes(k) ? 'checked' : ''}>${docs.labels[k]}</label>`,
                        )
                        .join(''),
                'Save draft',
                (v, data) => {
                    if (!data.has('required')) throw Error('Choose a required field.');
                    return change(action, {
                        ...v,
                        ...(item ? { item: id } : {}),
                        required: data.getAll('required'),
                    });
                },
            );
        case 'history':
            return ask(
                item.title + ' · v' + (item.revision || 1),
                Flow8.testSummary(item) || '<p>No recorded tests for this version.</p>',
            );
        case 'runChecks':
            return change('runChecks', { item: id }, 'Required fields checked.');
        case 'withdraw':
            return confirmChange(
                'Withdraw this draft?',
                'This draft can no longer be activated. Existing approved rules stay in effect.',
                action,
                { item: id },
                'Withdraw',
            );
        case 'approve':
        case 'retire':
            return confirmChange(
                action === 'approve' ? 'Activate rule?' : 'Retire rule?',
                item.title + ' · ' + item.required.map((k) => docs.labels[k]).join(', '),
                action,
                { item: id },
            );
        case 'upload':
            if (!active().length)
                return linkTo('Rules', 'An administrator must approve a rule before import.');
            return ask(
                'Manual import',
                select('rule', 'Active rule', options(active())) +
                    input('file', 'CSV, XLSX or text PDF', '', 'type="file" accept=".csv,.xlsx,.pdf"') +
                    '<p>This imports rows directly into the workspace. Use Documents for private inspection and mapping.</p>',
                'Map columns',
                async (v) => {
                    if (v.file.name.length > 180)
                        throw Error('Shorten the file name to 180 characters or fewer.');
                    const sheets = await docs.read(v.file);
                    if (pop.open) mapping(v.file, sheets, byId(v.rule), id);
                },
            );
        default:
            return Flow8.perform(action, id, item);
    }
}

document.addEventListener('click', (event) => {
    const b = event.target.closest('[data-do]');
    if (b) run(() => act(b.dataset.do, b.dataset.id));
});
$('menu').onclick = () => menu(!document.body.classList.contains('open'));
$('refresh').onclick = () => run(() => load());
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && document.body.classList.contains('open') && !pop.open) {
        menu(false);
        $('menu').focus();
    }
    if (e.key === 'Enter' && e.target.matches('#view input[name=name], #view input[name=jobTitle]')) {
        e.preventDefault();
        run(() => act('profile'));
    }
});
window.addEventListener('resize', () => {
    if (innerWidth > 760) menu(false);
});
window.addEventListener('pageshow', (e) => {
    if (e.persisted) location.reload();
});
window.addEventListener('focus', () => {
    if (!profile || busy || !org) return;
    api(base + '/' + org.id)
        .then((latest) => {
            if (!org || latest.id !== org.id) return;
            if (latest.role !== org.role) return location.reload();
            if (latest.version !== org.version) {
                if (pop.open || busy) tell('Workspace updated. Refresh before continuing.');
                else run(() => load());
            }
        })
        .catch(() => {});
});
pop.addEventListener('cancel', (e) => {
    if (busy) e.preventDefault();
});
pop.addEventListener('close', () => {
    if (pop.open) return;
    const refreshSessions = $('answerBox') || $('micChoice');
    InterviewCall.leave();
    pop.replaceChildren();
    if (refreshSessions && $('expertDesk')) ExpertDesk.list();
});
run(() => load());
