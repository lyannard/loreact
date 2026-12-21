/* Recovery controls shared by account access and the local workspace. */
(() => {
    'use strict';
    const $ = selector => document.querySelector(selector);
    const workspace = !!$('#stage');
    const panel = document.createElement('dialog');
    panel.className = 'lr-state';
    panel.setAttribute('aria-labelledby','lr-heading');
    panel.setAttribute('aria-describedby','lr-copy');
    document.body.append(panel);
    const bar = document.createElement('div');
    bar.className = 'lr-network';
    bar.setAttribute('role','status');
    bar.hidden = true;
    $('#content')?.before(bar);
    let locked = '', ready = false, owner, watch, timer, offline = !navigator.onLine;
    let savingFailed = false;
    const edits = new Set();

    const cases = {
        storage: ['Changes weren’t saved', 'Allow site storage or free up space on this device. Keep this tab open. Return to the form and save again.'],
        directory: ['Workspace changes weren’t saved', 'Allow site storage or free up space, then reload to resume from your last saved step.'],
        blocked: ['Browser storage unavailable', 'Allow site data for Loreact in this browser, then reload to continue.'],
        corrupt: ['Saved data can’t be opened', 'Loreact stopped loading to protect your saved data. Check that you’re using the correct browser profile. If this continues, contact your workspace administrator before clearing any data.'],
        stale: ['This workspace changed', 'Another tab saved changes. Copy any unfinished text below before loading the latest version. Reloading discards edits in this tab.'],
        session: ['Your session ended', 'Log in again to continue. Changes saved before the session ended will still be here.'],
        access: ['Workspace access changed', 'Your membership or permissions changed. Log in again to see the workspaces available to you.'],
        startup: ['Loreact couldn’t start', 'Check your connection and reload the page. If you opened the ZIP locally, start Loreact using the included preview server.'],
        service: ['Workspace service unavailable', 'This build needs the workspace service and a connected account. Ask your administrator to check the configuration.'],
        failed: ['This view couldn’t load', 'Copy unfinished text before reloading. Check the last saved state before repeating an action.'],
        uncertain: ['Check the last action', 'The result couldn’t be confirmed. Reload and check your history before trying again.']
    };
    function element(tag,text) {
        const el = document.createElement(tag);
        el.textContent = text;
        return el;
    }
    function button(label,fn,primary=false) {
        const b = element('button',label);
        b.type = 'button';
        if (primary) b.className = 'lr-main';
        b.onclick = fn;
        return b;
    }
    function dirty() {
        for (const el of edits) if (!el.isConnected) edits.delete(el);
        return [...edits].filter(el=>el.matches('textarea,input[type=text],input:not([type])') && el.value.trim() && el.getClientRects().length && !el.closest('.lr-state'));
    }
    document.addEventListener('input',event=>{
        const el = event.target;
        if (!workspace || !el.matches('textarea,input[type=text],input:not([type])') ||
            el.matches('[readonly],#searchJobs,#orgCode,[autocomplete*=password]')) return;
        edits.add(el);
    });
    document.addEventListener('change',event=>{
        if (event.target.matches('#modal select,#modal input[type=checkbox],#modal input[type=number],#modal input[type=date]'))
            edits.add(event.target);
    });
    function retry() {
        edits.clear();
        location.reload();
    }
    function login() {
        edits.clear();
        try { window.LoreactPreview.logout(); } catch { /* sign-in can check storage again */ }
        location.replace('login.html');
    }
    function content(kind,title,message) {
        panel.replaceChildren();
        panel.dataset.state = kind;
        const h = element('h2',title);
        h.id = 'lr-heading';
        h.tabIndex = -1;
        const p = element('p',message);
        p.id = 'lr-copy';
        panel.append(h,p);
        if (!panel.open) panel.showModal();
        h.focus({preventScroll:true});
    }
    function actions(...list) {
        const row = element('div','');
        row.className = 'lr-controls';
        row.append(...list);
        panel.append(row);
    }
    function problem(kind) {
        const restricted = ['session','access'].includes(kind);
        if (locked && !restricted) return;
        if (kind !== 'storage') {
            locked = kind;
            window.speechSynthesis?.cancel();
            window.dispatchEvent(new Event('loreact:locked'));
        } else savingFailed = true;
        content(kind,...cases[kind]);
        if (restricted) {
            edits.clear();
            document.body.classList.add('lr-locked');
            for (const other of document.querySelectorAll('dialog[open]')) {
                if (other !== panel) {
                    other.close();
                    other.replaceChildren();
                }
            }
            for (const node of document.body.children) {
                if (node!==panel && node.tagName!=='SCRIPT') node.inert=true;
            }
            return actions(button('Log in again',login,true));
        }
        if (kind === 'storage') return actions(button('Return to form',()=>panel.close(),true));
        const values = dirty();
        if (values.length) {
            const field = element('textarea','');
            field.readOnly = true;
            field.value = values.map(el=>el.value).join('\n\n');
            field.setAttribute('aria-label','Unfinished text');
            panel.append(field);
            actions(button('Select text',()=>{field.focus();field.select();}),button('Reload workspace',retry,true));
        } else {
            if (kind === 'stale') $('#lr-copy').textContent = 'Another tab saved changes. Reload the latest version before continuing.';
            const home = element('a','Back to home');
            home.href = 'index.html';
            actions(home,button('Reload',retry,true));
        }
    }
    function describe(error) {
        if (error?.name === 'SyntaxError') return 'corrupt';
        if (error?.name === 'SecurityError') return 'blocked';
        if (error?.name === 'QuotaExceededError') return 'storage';
        return error?.state || (ready?'failed':'startup');
    }
    function failure(error) {
        problem(describe(error));
    }
    function status() {
        if (locked) return;
        content('status','Workspace status','This preview saves changes in the current browser profile. Use one tab for editing.');
        const rows = element('dl','');
        let readable = false;
        try {
            localStorage.getItem('lr.studio.v3.directory');
            readable = true;
        } catch { /* No test data is written. */ }
        for (const [label,value] of [
            ['Workspace','Local preview'],
            ['Connection',offline?'Offline':'Online'],
            ['Browser storage',!readable?'Blocked':savingFailed?'Last save failed':'Available'],
            ['Session',window.LoreactPreview.current()?'Signed in':'Ended']
        ]) rows.append(element('dt',label),element('dd',value));
        panel.append(rows);
        actions(button('Check again',()=>{offline=!navigator.onLine;network();status();}),button('Done',()=>panel.close(),true));
    }
    function network(reconnected=false) {
        clearTimeout(timer);
        bar.hidden = !(offline || reconnected);
        if (!bar.hidden) {
            bar.replaceChildren(element('span',offline?'You’re offline. You can keep working in this local preview.':'You’re back online.'));
            if (offline) bar.append(button('Details',status));
            else timer = setTimeout(()=>bar.hidden=true,3200);
        }
    }
    for (const type of ['offline','online']) addEventListener(type,()=>{
        offline = type === 'offline';
        network(!offline);
        if (panel.open && panel.dataset.state==='status') status();
    });
    network();

    function check() {
        if (['access','session'].includes(locked) || !owner) return !locked;
        try {
            if (window.LoreactPreview.current() !== owner) problem('session');
            else {
                const state = watch?.();
                if (state) problem(state);
            }
        } catch (error) { failure(error); }
        return !locked;
    }
    function guard(event) {
        if (panel.contains(event.target)) return;
        if (locked || (owner && !check())) {
            event.preventDefault();
            event.stopImmediatePropagation();
        }
    }
    for (const type of ['click','submit']) document.addEventListener(type,guard,true);
    function discard(leave,importing=false) {
        if (locked) return;
        content('discard',importing?'Discard this import?':'Discard changes?',importing ?
            'Closing removes the selected file and column mapping from this form. No job will be submitted.' :
            'Your edits haven’t been saved. You can keep editing or discard them.');
        actions(button('Keep editing',()=>panel.close(),true),button('Discard',()=>{
            panel.close();
            leave();
        }));
    }
    function cancelModal(event) {
        const modal = $('#modal');
        if (!modal?.open || locked || panel.open || modal.dataset.busy==='true') return;
        if (event.type==='click' && !event.target.closest('#modal [data-action=close]')) return;
        if (!modal.querySelector('button[type=submit]') || ![...edits].some(el=>modal.contains(el))) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        discard(()=>modal.close());
    }
    document.addEventListener('click',cancelModal,true);
    $('#modal')?.addEventListener('cancel',cancelModal,true);
    addEventListener('keydown',event=>{
        if (!panel.open) return;
        event.stopImmediatePropagation();
        if (event.key==='Escape' && locked) event.preventDefault();
    },true);
    addEventListener('storage',check);
    addEventListener('focus',check);
    document.addEventListener('visibilitychange',()=>{if (!document.hidden) check();});
    panel.oncancel = event=>{if (locked) event.preventDefault();};
    addEventListener('error',event=>{
        if (event.target instanceof HTMLScriptElement) problem('startup');
        else if (event.error) failure(event.error);
    },true);
    addEventListener('unhandledrejection',event=>failure(event.reason));
    const startup = setTimeout(()=>{
        if (!ready && !locked) {
            content('loading','Opening Loreact…','Loading your workspace and checking access.');
            actions(button('Reload',retry,true));
        }
    },1200);
    window.LoreactSystem = {
        problem, failure, status, check, discard,
        get locked(){return !!locked;},
        saved(){savingFailed=false;},
        ready(email,validate) {
            clearTimeout(startup);
            owner = email;
            watch = validate;
            ready = true;
            if (panel.dataset.state==='loading') panel.close();
        }
    };
})();
