/* Original short, softly damped chimes. No external files or microphone access. */
(function (root) {
    'use strict';
    const scores = {
        join: [[0, 493.88, 0.68], [0.105, 659.26, 0.8], [0.195, 830.61, 0.59]],
        leave: [[0, 659.26, 0.65], [0.115, 493.88, 0.73], [0.205, 369.99, 0.55]],
        notice: [[0, 783.99, 0.73], [0.065, 987.77, 0.44]]
    };

    function waveform(kind, rate) {
        const short = kind === 'notice';
        const length = short ? 0.42 : 0.69;
        const out = new Float32Array(Math.ceil(length * rate));
        for (const [at, hz, gain] of scores[kind]) {
            for (let i = Math.ceil(at * rate); i < out.length; i++) {
                const t = i / rate - at;
                const fade = Math.min(1, (length - t - at) / 0.06);
                const envelope = (1 - Math.exp(-t * 210)) * Math.exp(-t * (short ? 13 : 9)) * fade;
                const phi = 2 * Math.PI * hz * t;
                const voice = Math.sin(phi) + 0.14 * Math.sin(phi * 2.003) * Math.exp(-18 * t)
                    + 0.055 * Math.sin(phi * 3.01) * Math.exp(-26 * t);
                out[i] += 0.26 * gain * envelope * voice;
            }
        }
        return out;
    }

    function create() {
        let context, current, previous = -Infinity;
        let prefs = { meetings:true, notices:true };
        const Audio = root.AudioContext || root.webkitAudioContext;
        function unlock() {
            if (!Audio) return;
            try {
                context ||= new Audio();
                if (context.state === 'suspended') context.resume().catch(()=>{});
                if (context.state === 'running') {
                    document.removeEventListener('pointerdown',unlock,true);
                    document.removeEventListener('keydown',unlock,true);
                }
            } catch { /* Visual notifications remain available. */ }
        }
        document.addEventListener('pointerdown',unlock,true);
        document.addEventListener('keydown',unlock,true);
        function play(kind, preview = false) {
            if (!scores[kind]) return false;
            if (!preview && (kind === 'notice' ? !prefs.notices : !prefs.meetings)) return false;
            if (!preview && kind === 'notice' && performance.now()-previous < 950) return false;
            if (preview || navigator.userActivation?.isActive) unlock();
            if (!context || context.state === 'closed') return false;
            if (context.state !== 'running' && !navigator.userActivation?.isActive) return false;
            try {
                const samples = waveform(kind,context.sampleRate);
                const buffer = context.createBuffer(1,samples.length,context.sampleRate);
                buffer.copyToChannel(samples,0);
                if (current) current.stop();
                current = context.createBufferSource();
                current.buffer = buffer;
                current.connect(context.destination);
                current.start();
                previous = performance.now();
                return true;
            } catch { return false; }
        }
        return { play, configure(next) { prefs = next; } };
    }
    root.LoreactChimes = { create, waveform };
    if (typeof module !== 'undefined') module.exports = root.LoreactChimes;
})(typeof window==='undefined'?globalThis:window);
