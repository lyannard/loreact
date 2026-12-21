/* Browser-only preview. No application credentials or server tokens. */
window.LoreactPreview = (() => {
    'use strict';
    const prefix = 'lr.access.v3.';
    const accounts = () => JSON.parse(localStorage.getItem(prefix + 'accounts') || '[]');
    const find = email => accounts().find(user => user.email === email);
    const persist = user => {
        const others = accounts().filter(row => row.email !== user.email);
        localStorage.setItem(prefix + 'accounts', JSON.stringify([...others, user]));
    };
    function digits() {
        const number = new Uint32Array(1);
        do crypto.getRandomValues(number); while (number[0] >= 4294000000);
        return String(number[0] % 1000000).padStart(6, '0');
    }
    function current() {
        const session = JSON.parse(sessionStorage.getItem(prefix + 'session') || 'null');
        const user = session && find(session.email);
        return user?.verified && user.version === session.version ? user.email : null;
    }
    function login(user) {
        sessionStorage.setItem(prefix + 'session',JSON.stringify({email:user.email,version:user.version}));
        location.replace('dashboard.html');
    }
    function logout() {
        sessionStorage.removeItem(prefix + 'session');
        sessionStorage.removeItem(prefix + 'challenge');
    }
    function issue(email, purpose) {
        logout();
        const challenge = {email, purpose, code:digits(), issued:Date.now(), attempts:0};
        sessionStorage.setItem(prefix + 'challenge',JSON.stringify(challenge));
    }
    function challenge() {
        return JSON.parse(sessionStorage.getItem(prefix + 'challenge') || 'null');
    }
    async function derive(pass,salt) {
        const encoder = new TextEncoder();
        const key = await crypto.subtle.importKey('raw',encoder.encode(pass),'PBKDF2',false,['deriveBits']);
        const bytes = await crypto.subtle.deriveBits({
            name:'PBKDF2',salt:encoder.encode(salt),hash:'SHA-256',iterations:210000
        },key,256);
        return btoa(String.fromCharCode(...new Uint8Array(bytes)));
    }
    async function setPassword(user, pass) {
        user.salt = crypto.randomUUID();
        user.digest = await derive(pass,user.salt);
        user.version = crypto.randomUUID();
        persist(user);
    }
    async function authenticate(email,pass,signup) {
        if (!/^[^@\s]+@example\.com$/i.test(email)) throw Error("Use an @example.com address for this demo.");
        const user = find(email);
        if (signup) {
            if (user) throw Error('This preview account exists. Log in to continue or reset your password.');
            await setPassword({email,verified:false},pass);
        } else {
            if (!user || await derive(pass,user.salt) !== user.digest)
                throw Error('Check your email and password. New here? Sign up first.');
            if (user.verified) return login(user);
        }
        issue(email,'verify');
        location.assign('verify.html');
    }
    function verify(code) {
        const c = challenge();
        if (!c || Date.now()-c.issued >= 600000 || c.attempts>=5)
            throw Error('This code has expired or reached its attempt limit. Request a new code.');
        if(c.code!==code) {
            c.attempts++;
            sessionStorage.setItem(prefix+'challenge',JSON.stringify(c));
            throw Error(c.attempts===5?'Too many attempts. Request a new code.':'That code doesn’t match. Check the six digits.');
        }
        const user=find(c.email);
        if (!user) throw Error('No matching preview account. Sign up to continue.');
        if(c.purpose==='recover'){
            sessionStorage.removeItem(prefix+'challenge');
            return user;
        }
        user.verified=true;
        persist(user);
        login(user);
        sessionStorage.removeItem(prefix+'challenge');
    }
    return {digits,current,logout,find,issue,challenge,authenticate,verify,setPassword};
})();
