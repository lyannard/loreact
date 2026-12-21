/* Demo profile only: no credentials persisted. API operations intentionally disabled pending backend contract. */
(function (root) {
    'use strict';
    const KEY = () => 'lr.studio.v3.profile.' + window.profileId, defaults = { name: 'Account', email: window.LoreactPreview.current(), jobTitle: '' };
    const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    function get() { try {
        return { ...defaults, ...JSON.parse(localStorage.getItem(KEY()) || '{}') };
    }
    catch {
        return { ...defaults };
    } }
    function syncProfile(remote) { let p = remote ? { name: 'Account' } : get(); document.getElementById('profileName').textContent = p.name; document.getElementById('profileInitials').textContent = p.name.trim().split(/\s+/).slice(0, 2).map(x => x[0]?.toUpperCase() || '').join('') || 'U'; }
    function render(remote) { if (remote)
        return '<div class="titlebar"><h1>Account</h1></div><p class="sub">Account management is unavailable until the authenticated profile API is connected.</p>'; const p = get(); return `<div class="titlebar"><h1>Account</h1></div><p class="sub">Manage your personal profile and preferences.</p><div class="account-layout"><section class="panel boxpad"><h2>Profile</h2><form id="profileForm"><div class="formrow"><label for="accountName">Display name</label><input id="accountName" required maxlength="80" value="${esc(p.name)}" autocomplete="off"></div><div class="formrow"><label for="accountEmail">Verified email</label><input id="accountEmail" value="${esc(p.email)}" readonly><small>Local preview identity.</small></div><div class="formrow"><label for="accountTitle">Job title</label><input id="accountTitle" maxlength="80" value="${esc(p.jobTitle)}"></div><button class="primary" type="submit">Save profile</button></form></section><section class="panel boxpad"><h2>Preferences</h2><form id="accountPreferences"><div class="formrow"><label for="accountTheme">Appearance</label><select id="accountTheme"><option value="light">Light</option><option value="dark">Dark</option></select></div><button class="primary" type="submit">Save preferences</button></form><div class="wk-account"><h3>Sounds</h3><p>Meeting and notification sounds for this workspace.</p><button type="button" class="secondary" data-work="sounds">Sound settings</button></div></section><section class="panel boxpad"><h2>Security</h2><div class="account-row"><div><b>Password</b><p>Reset your password using an email code.</p></div><button class="secondary" id="changePassword">Reset password</button></div><div class="account-row"><div><b>Session</b><p>Leave this demonstration workspace.</p></div><button class="secondary" data-action="logout">Log out</button></div></section><section class="panel boxpad"><h2>Privacy & data</h2><div class="account-row"><div><b>Profile data</b><p>Download your locally stored demo profile.</p></div><button class="secondary" id="exportProfile">Export profile</button></div><p><a href="privacy.html">Privacy policy</a> · <a href="terms.html">Terms &amp; Conditions</a></p></section></div>`; }
    function bind({ remote, D, show, notify, render, guide }) { if (remote)
        return; const $ = id => document.getElementById(id); $('profileForm').onsubmit = e => { e.preventDefault(); const name = $('accountName').value.trim(); if (!name)
        return notify('Enter a display name'); try {
        localStorage.setItem(KEY(), JSON.stringify({ ...get(), name, jobTitle: $('accountTitle').value.trim() }));
        syncProfile(false);
        render();notify('Profile saved');
    }
    catch {
        notify('Local storage is unavailable');
    } }; $('accountTheme').value = document.documentElement.classList.contains('dark') ? 'dark' : 'light'; $('accountPreferences').onsubmit = e => { e.preventDefault(); try {
        const theme = $('accountTheme').value;
        localStorage.setItem('loreact-theme', theme);
        document.documentElement.classList.toggle('dark', theme === 'dark');
        $('logo').src = theme === 'dark' ? 'assets/logo-light.png' : 'assets/logo.png';
        notify('Preferences saved');
    }
    catch {
        notify('Local storage is unavailable');
    } }; $('changePassword').onclick = () => {
        location.assign('recover.html');
    };
    $('exportProfile').onclick = () => { const u = URL.createObjectURL(new Blob([JSON.stringify(get(), null, 2)], { type: 'application/json' })), a = document.createElement('a'); a.href = u; a.download = 'loreact-demo-profile.json'; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); }; }
    root.LoreactAccount = { render, bind, syncProfile, profileKey: KEY };
})(window);
