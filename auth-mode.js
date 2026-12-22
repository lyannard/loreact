/* Shared mode control for the local preview and the Phase 1 service. */
window.mountAccessMode = function mountAccessMode(initialMode, onChange) {
    const group = document.createElement('div');
    group.className = 'access-mode';
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', 'Account access');
    const actions = [['login', 'Log in'], ['signup', 'Sign up']];
    const buttons = new Map();
    const form = document.getElementById('access');
    const password = document.getElementById('password');
    const reveal = document.getElementById('reveal');
    const submit = form.querySelector('[type=submit]');
    let mode;
    function select(next, updateAddress) {
        if (mode === next || form.dataset.busy === 'true') return;
        if (mode) password.value = '';
        mode = next;
        const signup = mode === 'signup';
        if (updateAddress) history.replaceState(null, '', mode + '.html');
        document.title = (signup ? 'Sign up' : 'Log in') + ' | Loreact';
        for (const [key, button] of buttons) {
            button.setAttribute('aria-pressed', String(mode === key));
        }
        password.type = 'password';
        password.placeholder = signup ? 'At least 12 characters' : 'Enter your password';
        reveal.textContent = 'Show';
        document.getElementById('forgot').hidden = signup;
        submit.textContent = signup ? 'Create account' : 'Log in';
        onChange(mode);
    }
    for (const [key, label] of actions) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = label;
        button.dataset.mode = key;
        button.onclick = () => select(key, true);
        group.append(button);
        buttons.set(key, button);
    }
    document.querySelector('.auth h1').after(group);
    select(initialMode, false);
};
