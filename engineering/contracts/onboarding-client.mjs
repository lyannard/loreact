/**
 * Proposed Phase 2 transport adapter. Supply the authenticated session's
 * same-origin request function, including CSRF and idempotency handling.
 * This adapter deliberately has no fallback to local records.
 */
export function onboardingClient(request) {
    const segment = value => {
        if (!/^[a-zA-Z0-9_-]{1,128}$/.test(String(value ?? ''))) {
            throw new TypeError('Invalid identifier');
        }
        return encodeURIComponent(value);
    };
    const post = (url, body = {}) => request(url, {method:'POST', body});
    const org = id => '/organizations/' + segment(id);
    return Object.freeze({
        bootstrap: () => request('/onboarding'),
        saveProgress: (step, answers, revision) =>
            request('/onboarding', {method:'PATCH', body:{step, answers, revision}}),
        create: ({name, industry, business, size}) =>
            post('/organizations', {name, industry, business, size}),
        invite: (id, email, role) => {
            if (!['Expert', 'Employee', 'Finance reviewer'].includes(role)) {
                throw new TypeError('Invalid invitation role');
            }
            return post(org(id) + '/invitations', {email, role});
        },
        renew: (id, inviteId) =>
            post(org(id) + '/invitations/' + segment(inviteId) + '/renew'),
        revoke: (id, inviteId) =>
            request(org(id) + '/invitations/' + segment(inviteId), {method:'DELETE'}),
        resolve: code => {
            if (typeof code !== 'string' || !/^[0-9]{6}$/.test(code)) {
                throw new TypeError('Use a six-digit code');
            }
            return post('/invitations/resolve', {code});
        },
        accept: inviteId => post('/invitations/' + segment(inviteId) + '/accept'),
        finish: (id, {name, job, team, duties, tools, goal}) =>
            post(org(id) + '/onboarding', {name, job, team, duties, tools, goal}),
        select: id => post(org(id) + '/select')
    });
}
