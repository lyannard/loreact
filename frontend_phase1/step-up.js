'use strict';

// A fresh Google authorization may replace a password for one sensitive action.
// Only an opaque, session-bound receipt comes back to the requesting form.
window.enableGoogleConfirmation = function enableGoogleConfirmation(request, report) {
    if (window.googleConfirmationReady || !window.BroadcastChannel) return;
    window.googleConfirmationReady = true;
    function attach() {
        for (const input of document.querySelectorAll(
            'input[type=password][autocomplete=current-password]',
        )) {
            if (input.dataset.confirmation) continue;
            input.dataset.confirmation = 'ready';
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'secondary';
            button.textContent = 'Confirm with Google';
            const parent = input.closest('label') || input;
            parent.after(button);
            button.onclick = async () => {
                const child = window.open('about:blank', '_blank', 'popup,width=510,height=650');
                if (!child) return report('Allow pop-ups to confirm your Google account.');
                child.opener = null;
                button.disabled = true;
                try {
                    const { url } = await request();
                    const redirect = new URL(url).searchParams.get('redirect_to');
                    const state = new URL(redirect).searchParams.get('state');
                    const channel = new BroadcastChannel('loreact-' + state);
                    const cleanup = () => {
                        clearInterval(timer);
                        channel.close();
                        button.disabled = false;
                    };
                    const until = Date.now() + 300000;
                    const timer = setInterval(() => {
                        if (child.closed || !input.isConnected || Date.now() > until) cleanup();
                    }, 800);
                    channel.onmessage = ({ data }) => {
                        cleanup();
                        if (!/^google:[a-zA-Z0-9_-]{43}$/.test(data.ticket)) return;
                        input.value = data.ticket;
                        input.readOnly = true;
                        input.autocomplete = 'off';
                        button.textContent = 'Confirmed. Submit within two minutes.';
                        const reset = () => {
                            if (input.value !== data.ticket && input.value) return;
                            input.value = '';
                            input.readOnly = false;
                            input.autocomplete = 'current-password';
                            button.textContent = 'Confirm with Google';
                        };
                        input.form.addEventListener('submit', () => setTimeout(reset), { once: true });
                        setTimeout(reset, 120000);
                    };
                    child.location.replace(url);
                } catch (error) {
                    child.close();
                    button.disabled = false;
                    report(error.message);
                }
            };
        }
    }
    attach();
    new MutationObserver(attach).observe(document.body, { childList: true, subtree: true });
};
