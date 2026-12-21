'use strict';
const $ = (id) => document.getElementById(id);
const page = document.body.dataset.page;
const status = $('status');
let csrfToken = '';
let policyVersion = '';
function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const logo = document.querySelector('.brand img');
    if (logo) {
        logo.src = theme === 'dark' ? '/assets/symbol-light.png' : '/assets/symbol.png';
    }
    try {
        localStorage.setItem('loreact-theme', theme);
    } catch (_) {
        // Appearance storage is optional; identity is never stored here.
    }
}
try {
    applyTheme(localStorage.getItem('loreact-theme') === 'dark' ? 'dark' : 'light');
} catch (_) {
    applyTheme('light');
}
$('theme').addEventListener('click', () => {
    applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
});
function message(text, error = false) {
    status.textContent = text;
    status.dataset.error = String(error);
}
async function api(path, method = 'GET', body) {
    const headers = { Accept: 'application/json' };
    if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
        headers['X-CSRF-Token'] = csrfToken;
    }
    const response = await fetch('/api/v1' + path, {
        method,
        headers,
        credentials: 'same-origin',
        cache: 'no-store',
        body: body === undefined ? undefined : JSON.stringify(body),
    });
    const result = await response.json().catch(() => {
        throw Error('Unable to read the server response. Refresh and try again.');
    });
    if (!response.ok) {
        if (
            response.status === 401 &&
            page === 'dashboard' &&
            ['session_expired', 'session_required'].includes(result.code)
        ) {
            location.replace('/login.html');
        }
        if (result.code === 'factor_required' && $('access')) {
            if (!$('factorCode'))
                $('access')
                    .querySelector('[type=submit]')
                    .insertAdjacentHTML(
                        'beforebegin',
                        '<label class="field" for="factorCode">Authenticator code or recovery key</label><input class="input" name="factorCode" id="factorCode" maxlength="64" autocomplete="one-time-code">',
                    );
            $('factorCode').focus();
        }
        if (result.code === 'factor_required' && $('verifyForm'))
            throw Error(
                'Two-step verification is enabled. Log in with your password and authenticator code.',
            );
        throw new Error(result.message || 'The request could not be completed.');
    }
    return result;
}
function bind(formId, handler) {
    const form = $(formId);
    if (!form) return;
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const button = form.querySelector('[type="submit"]');
        if (button.disabled) return;
        form.dataset.busy = 'true';
        button.disabled = true;
        message('');
        try {
            await handler(Object.fromEntries(new FormData(form)), form);
        } catch (error) {
            message(error.message || 'Connection failed. Try again.', true);
        } finally {
            delete form.dataset.busy;
            button.disabled = false;
        }
    });
}
function afterLogin(result) {
    if (!result.replacementRecovery) return location.replace('/workspace.html');
    const main = document.querySelector('main');
    main.innerHTML =
        '<h1>Save your new recovery key</h1><p>Your previous key has been used. Store this replacement offline. If you lost your authenticator, use this key and your password in Security to disable it, then set up a new one.</p><code class="recovery-key"></code><button class="primary" type="button">I saved my key</button>';
    main.querySelector('code').textContent = result.replacementRecovery;
    main.querySelector('button').onclick = () => location.replace('/workspace.html');
    window.addEventListener('pagehide', () => main.replaceChildren(), { once: true });
    window.addEventListener('pageshow', (e) => {
        if (e.persisted) location.replace('/workspace.html');
    });
}
async function init() {
    if (page === 'dashboard') {
        const data = await api('/account');
        csrfToken = data.csrfToken;
        policyVersion = data.policyVersion;
        const profile = data.profile;
        $('profileEmail').textContent = profile.email;
        $('name').value = profile.name;
        $('jobTitle').value = profile.jobTitle;
        $('appearance').value = profile.theme;
        $('profileForm').elements.notifications.checked = profile.notifications;
        applyTheme(profile.theme);
        $('consentPanel').hidden = !profile.policyRequired;
        $('openWorkspace').hidden = profile.policyRequired || !!profile.deletionRequestedAt;
        if (profile.deletionRequestedAt) {
            $('deletionForm').hidden = true;
            $('deletionStatus').textContent = 'Your deletion request is pending.';
        }
        bind('profileForm', async (values, form) => {
            await api('/account/profile', 'PATCH', {
                ...values,
                notifications: form.elements.notifications.checked,
            });
            applyTheme(values.theme);
            message('Profile saved.');
        });
        bind('consentForm', async () => {
            await api('/account/consent', 'POST', { policyVersion, consent: true });
            $('consentPanel').hidden = true;
            location.replace('/workspace.html');
        });
        bind('passwordForm', async (values, form) => {
            await api('/account/password', 'POST', values);
            form.reset();
            location.replace('/login.html');
        });
        bind('deletionForm', async (values, form) => {
            const result = await api('/account/delete', 'POST', {
                currentPassword: values.deletePassword,
                confirmation: values.confirmation,
            });
            form.reset();
            $('openWorkspace').hidden = true;
            form.hidden = true;
            $('deletionStatus').textContent = result.message;
        });
        $('logout').addEventListener('click', async () => {
            try {
                await api('/auth/logout', 'POST', {});
                location.replace('/login.html');
            } catch (error) {
                message(error.message, true);
            }
        });
        return;
    }
    const data = await api('/auth/csrf');
    if (data.localInbox && location.origin === 'http://localhost:8000') {
        const note = document.createElement('p');
        note.className = 'hint';
        const link = document.createElement('a');
        link.href = 'http://127.0.0.1:8025/';
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = 'Open test inbox';
        note.append('Use test details only. ', link);
        const hint = document.querySelector('main .hint');
        if (hint && page === 'verify') hint.replaceWith(note);
        else status.before(note);
    }
    csrfToken = data.csrfToken;
    policyVersion = data.policyVersion;
    if ($('access')) {
        const form = $('access');
        const submit = form.querySelector('[type=submit]');
        let signup = false;
        $('reveal').onclick = () => {
            const hidden = $('password').type === 'password';
            $('password').type = hidden ? 'text' : 'password';
            $('reveal').textContent = hidden ? 'Hide' : 'Show';
        };
        window.mountAccessMode(page, (next) => {
            signup = next === 'signup';
            $('password').autocomplete = signup ? 'new-password' : 'current-password';
            $('password').minLength = signup ? 12 : 1;
            if ($('factorCode')) {
                $('factorCode').previousElementSibling.remove();
                $('factorCode').remove();
            }
            $('policy').hidden = !signup;
            $('agree').disabled = !signup;
            $('agree').required = signup;
            $('agree').checked = false;
            $('verifyLink').hidden = signup;
            submit.disabled = signup && !data.registrationEnabled;
            message(submit.disabled ? 'Registration is not open yet.' : '', submit.disabled);
        });
        bind('access', async (values) => {
            if (signup && (!data.registrationEnabled || !$('agree').checked)) {
                throw Error('Registration requires enabled signup and agreement to the policies.');
            }
            const payload = { email: values.email, password: values.password };
            if (!signup && values.factorCode) payload.factorCode = values.factorCode.trim();
            if (signup) Object.assign(payload, { policyVersion, consent: true });
            const result = await api(signup ? '/auth/signup' : '/auth/login', 'POST', payload);
            form.reset();
            if (signup) location.replace('/verify.html');
            else afterLogin(result);
        });
        return;
    }
    bind('verifyForm', async (values, form) => {
        const result = await api('/auth/verify', 'POST', values);
        form.reset();
        afterLogin(result);
    });
    if ($('resend')) {
        $('resend').addEventListener('click', async () => {
            if (!$('email').reportValidity()) return;
            try {
                await api('/auth/resend-verification', 'POST', { email: $('email').value });
                message('If eligible, a new code has been sent.');
            } catch (error) {
                message(error.message, true);
            }
        });
    }
    bind('recoverForm', async (values) => {
        await api('/auth/recover', 'POST', values);
        $('resetEmail').value = values.email;
        $('resetForm').hidden = false;
        message('If the account exists, a recovery code has been sent.');
    });
    bind('resetForm', async (values, form) => {
        await api('/auth/reset', 'POST', {
            email: values.resetEmail,
            code: values.code,
            newPassword: values.newPassword,
        });
        form.reset();
        location.replace('/login.html');
    });
}
init().catch((error) => message(error.message || 'Service unavailable.', true));
