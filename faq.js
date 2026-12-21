(() => {
    'use strict';
    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    document.querySelectorAll('.faq-list details').forEach(d => { const summary = d.querySelector('summary'), body = d.querySelector('.faq-answer'); if (!summary || !body || !body.animate)
        return; let animation = null, target = d.open; summary.addEventListener('click', e => { if (reduce.matches) {
        if (animation) {
            animation.cancel();
            animation = null;
            body.style.height = '';
            d.classList.remove('faq-closing');
            d.open = target;
        }
        return;
    } e.preventDefault(); let start = d.open ? body.getBoundingClientRect().height : 0; target = !target; if (animation) {
        animation.cancel();
        animation = null;
    } if (target)
        d.open = true; d.classList.toggle('faq-closing', !target); body.style.height = 'auto'; let end = target ? body.scrollHeight : 0; body.style.height = start + 'px'; let a = body.animate([{ height: start + 'px' }, { height: end + 'px' }], { duration: 260, easing: 'cubic-bezier(.2,.7,.2,1)', fill: 'forwards' }); animation = a; a.onfinish = () => { if (animation !== a)
        return; animation = null; d.open = target; body.style.height = ''; a.cancel(); d.classList.remove('faq-closing'); }; }); });
})();
