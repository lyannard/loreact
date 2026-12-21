(() => {
    'use strict';
    const api=window.LoreactPreview;
    const $=id=>document.getElementById(id);
    const mode=document.body.dataset.mode;
    const main=document.querySelector('main');
    function appearance(){
        const dark=document.documentElement.dataset.theme==='dark';
        document.querySelector('[data-brand=symbol]').src=dark?'assets/symbol-light.png':'assets/symbol.png';
        $('theme').innerHTML=`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">${studioIcons[dark?'Sun':'Moon']}</svg>`;
    }
    $('theme').onclick=()=>{
        const theme=document.documentElement.dataset.theme==='dark'?'light':'dark';
        document.documentElement.dataset.theme=theme;
        localStorage.setItem('loreact-theme',theme);
        appearance();
    };
    appearance();
    if(!mode)return;
    const email=`<label class="field" for="email">Email</label>
        <input class="input" id="email" type="email" autocomplete="off" maxlength="120" placeholder="you@example.com" required>`;
    const password=`<label class="field" for="password">${mode==='verify'?'New password':'Password'}</label>
        <div class="password"><input id="password" class="input" required autocomplete="off" type="password" minlength="12" maxlength="128" placeholder="At least 12 characters">
        <button type="button" class="reveal" id="reveal">Show</button></div>`;
    const link=(page,label)=>`<a href="${page}.html">${label}</a>`;
    function form(title,subtitle,html,label,footer,submit) {
        $('body').innerHTML=`<h1>${title}${subtitle ? '<span>'+subtitle+'</span>' : ''}</h1>
            <form id="access">${html}<p id="error" class="error" role="alert"></p>
            <button class="primary" type="submit">${label}</button></form>${footer}`;
        if($('reveal'))$('reveal').onclick=()=>{
            const visible=$('password').type==='text';
            $('password').type=visible?'password':'text';
            $('reveal').textContent=visible?'Show':'Hide';
        };
        $('access').onsubmit=async event=>{
            event.preventDefault();
            const button=event.currentTarget.querySelector('.primary');
            if(button.disabled)return;
            const status=$('error');
            status.textContent='';
            button.disabled=true;
            const activeForm=event.currentTarget;
            activeForm.dataset.busy='true';
            try {await submit($('email')?.value.trim().toLowerCase(),$('password')?.value);}
            catch(error){
                if (['SecurityError','QuotaExceededError','SyntaxError'].includes(error.name)) {
                    window.LoreactSystem.failure(error);
                } else status.textContent=error.message;
            }
            finally {button.disabled=false;delete activeForm.dataset.busy;}
        };
    }
    const warning='<p class="hint preview-warning">Demo only. Use an @example.com address and a made-up password.</p>';
    function credentials(){
        let signup = false;
        const fields = password.replace(
            '<label class="field" for="password">Password</label>',
            '<div class="password-row"><label class="field" for="password">Password</label>' +
            '<a id="forgot" href="recover.html">Forgot password?</a></div>'
        );
        form('Loreact demo', '', email + fields + warning, 'Log in',
            '<button type="button" class="secondary" id="fill">Use sample credentials</button>' +
            '<p class="legalcopy">' + link('terms','Terms & Conditions') + ' · ' +
            link('privacy','Privacy Policy') + '</p>',
            (address,pass) => api.authenticate(address,pass,signup));
        window.mountAccessMode(mode, next => {
            signup = next === 'signup';
            document.body.dataset.mode = next;
            $('error').textContent = '';
        });
        $('fill').onclick = () => {
            $('email').value = 'demo@example.com';
            $('password').value = 'LoreactDemo2026!';
            $('error').textContent = !signup && !api.find('demo@example.com')
                ? 'Select Sign up to create this sample account first.' : '';
        };
    }
    function verification(){
        const c=api.challenge();
        if(!c){$('body').innerHTML='<h1>Verification closed</h1><p class="switch">'+link('login','Return to login')+'</p>';return;}
        const reset=c.purpose==='recover';
        form(reset?'Reset your password':'Verify your email','Enter the six-digit demo code',
            `<p class="address" id="address"></p><label class="field" for="otp">Email code</label>
            <input class="input digits" id="otp" inputmode="numeric" autocomplete="one-time-code" required pattern="[0-9]{6}" maxlength="6" autofocus>
            <p class="hint">Valid for 10 minutes. This is separate from your organization code.</p>`,
            reset?'Verify code':'Verify and continue',
            `<p class="switch"><button id="resend">Resend code</button></p>
            <p class="demo-note" role="status">Preview inbox · No email sent<br><b id="previewCode"></b></p>
            <p class="switch">${link('login','Use another account')}</p>`,()=>{
                const user=api.verify($('otp').value);
                if(user)form('Choose a new password','',password+warning,'Save password','',async(_,pass)=>{
                    await api.setPassword(user,pass);
                    $('body').innerHTML='<h1>Password updated</h1><a class="primary" href="login.html">Log in</a>';
                });
            });
        $('address').textContent=c.email;
        $('previewCode').textContent=c.code;
        const tick=()=>{
            if(!$('resend'))return;
            const remaining=Math.ceil((c.issued+30000-Date.now())/1000);
            $('resend').disabled=remaining>0;
            $('resend').textContent=remaining>0?'Resend in '+remaining+'s':'Resend code';
            if(remaining>0)setTimeout(tick,1000);
        };
        tick();
        $('resend').onclick=()=>{api.issue(c.email,c.purpose);verification();};
    }
    if(mode==='verify')verification();
    else if(mode==='recover')form('Forgot your password?','Enter your account email',email+warning,'Send reset code',
        `<p class="switch">${link('login','Back to login')}</p>`,address=>{
            if(!api.find(address))throw Error('No preview account on this device for that address.');
            api.issue(address,'recover');
            location.assign('verify.html');
        });
    else credentials();
    window.LoreactSystem.ready();
})();
