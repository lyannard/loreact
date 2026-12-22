'use strict';
const InterviewCall = (() => {
    const sound = LoreactChimes.create();
    let mic,
        audio,
        preview,
        generation = 0,
        socket,
        animation,
        joined = false,
        recording = false;
    const status = (message) => {
        if ($('deviceStatus')) $('deviceStatus').textContent = message;
    };
    function stopMic() {
        cancelAnimationFrame(animation);
        mic?.getTracks().forEach((track) => track.stop());
        mic = null;
        audio?.close().catch(() => {});
        audio = null;
    }
    function mute() {
        generation++;
        stopMic();
        socket?.close();
        socket = null;
        recording = false;
        if ($('recordVoice')) $('recordVoice').textContent = 'Dictate answer';
        if ($('voiceMute')) $('voiceMute').disabled = true;
        if ($('pop').querySelector('[type=submit]')) $('pop').querySelector('[type=submit]').disabled = false;
    }
    function cleanup() {
        mute();
        stopSpeech();
        preview?.getTracks().forEach((track) => track.stop());
        preview = null;
    }
    function leave() {
        automatic = false;
        clip = null;
        cleanup();
        if (joined) sound.play('leave');
        joined = false;
    }
    function enter() {
        cleanup();
        sound.configure({ meetings: org.personal?.meetings !== false });
        if (!joined) sound.play('join');
        joined = true;
    }
    let selected = '',
        speed = 1,
        automatic = false,
        generated = false,
        player,
        playback,
        pending,
        delay,
        clip;
    function stopSpeech() {
        clearTimeout(delay);
        pending?.abort();
        pending = null;
        window.speechSynthesis?.cancel();
        if (playback) {
            const { gain, source } = playback;
            gain.gain.cancelScheduledValues(player.currentTime);
            gain.gain.setTargetAtTime(0, player.currentTime, 0.008);
            source.stop(player.currentTime + 0.035);
            playback = null;
        }
    }
    function voices() {
        const rank = (v) =>
            (/natural|enhanced|premium|neural/i.test(v.name) ? 4 : 0) +
            (v.default ? 2 : 0) +
            (v.lang === navigator.language ? 1 : 0);
        return (window.speechSynthesis?.getVoices() || [])
            .filter((v) => v.localService && /^en(-|_|$)/i.test(v.lang))
            .sort((a, b) => rank(b) - rank(a));
    }
    function choices() {
        const el = document.getElementById('speakerChoice');
        if (!el) return;
        const previous = el.value || selected;
        el.replaceChildren(
            new Option('Automatic · local English', ''),
            ...voices().map(
                (v) => new Option(v.name + ' · ' + v.lang, v.voiceURI, false, previous === v.voiceURI),
            ),
        );
    }
    window.speechSynthesis?.addEventListener?.('voiceschanged', choices);
    function preferences(auto, useProvider) {
        selected = $('speakerChoice').value;
        speed = Number($('pace').value);
        automatic = Boolean(auto);
        generated = Boolean(useProvider);
        if (generated && window.AudioContext && !player) player = new AudioContext();
    }
    function speak(text) {
        stopSpeech();
        const list = voices();
        const voice = list.find((v) => v.voiceURI === selected) || list[0];
        if (!voice) return status('No local English voice available. You can continue by reading.');
        const speech = new SpeechSynthesisUtterance(
            text.replace(/\bSKU\b/g, 'S K U').replace(/\bmm\b/g, 'millimetres'),
        );
        speech.voice = voice;
        speech.lang = voice.lang;
        speech.rate = speed;
        speech.onerror = (e) => {
            if (!['interrupted', 'canceled'].includes(e.error)) status('Device playback unavailable.');
        };
        window.speechSynthesis.speak(speech);
    }
    async function read(d, path) {
        if (recording || socket) return;
        if (!generated || !player) return speak(d.question);
        stopSpeech();
        const controller = (pending = new AbortController());
        const key = d.id + ':' + d.version;
        try {
            if (player.state === 'suspended') await player.resume();
            if (controller.signal.aborted) return;
            if (clip?.key !== key) {
                status('Preparing audio…');
                const response = await fetch('/api/v1' + path + '/playback', {
                    method: 'POST',
                    cache: 'no-store',
                    signal: controller.signal,
                    credentials: 'same-origin',
                    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
                    body: JSON.stringify({ item: d.id, version: d.version }),
                });
                if (!response.ok) throw Error();
                const buffer = await player.decodeAudioData(await response.arrayBuffer());
                if (controller.signal.aborted) return;
                clip = { key, buffer };
            }
            const source = player.createBufferSource();
            source.buffer = clip.buffer;
            const gain = player.createGain();
            source.connect(gain).connect(player.destination);
            const start = player.currentTime + 0.025;
            const end = start + clip.buffer.duration;
            const ramp = Math.min(0.012, clip.buffer.duration / 3);
            gain.gain.setValueAtTime(0, start);
            gain.gain.linearRampToValueAtTime(1, start + ramp);
            gain.gain.setValueAtTime(1, end - ramp);
            gain.gain.linearRampToValueAtTime(0, end);
            playback = { source, gain };
            source.onended = () => {
                if (playback?.source === source) playback = null;
            };
            source.start(start);
            status('Question playback ready.');
        } catch {
            if (!controller.signal.aborted) {
                status('Provider unavailable. Using the device voice.');
                speak(d.question);
            }
        }
    }
    async function acquire(num, chosen) {
        if (!isSecureContext || !navigator.mediaDevices) throw Error();
        const deviceId = chosen || $('micChoice')?.value;
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: deviceId ? { deviceId: { exact: deviceId } } : true,
        });
        if (num !== generation || !pop.open) {
            stream.getTracks().forEach((t) => t.stop());
            throw Error();
        }
        mic = stream;
        audio = new AudioContext({ sampleRate: 16000 });
        await audio.resume();
        if (num !== generation || audio.sampleRate !== 16000) throw Error();
        return audio.createMediaStreamSource(mic);
    }
    function deviceSetup() {
        choices();
        $('testVoice').onclick = () => {
            preferences(false, false);
            speak('Which supplier details would you check before approving this item?');
        };
        $('testMic').onclick = async () => {
            mute();
            const n = generation;
            try {
                const source = await acquire(n);
                const meter = audio.createAnalyser();
                source.connect(meter);
                const devices = await navigator.mediaDevices.enumerateDevices();
                if (n !== generation) return;
                const selected = mic.getAudioTracks()[0].getSettings().deviceId;
                $('micChoice').replaceChildren(
                    ...devices
                        .filter((x) => x.kind === 'audioinput')
                        .map(
                            (x, i) =>
                                new Option(
                                    x.label || 'Microphone ' + (i + 1),
                                    x.deviceId,
                                    false,
                                    x.deviceId === selected,
                                ),
                        ),
                );
                const samples = new Float32Array(1024);
                let high = 0;
                function tick() {
                    if (n !== generation) return;
                    meter.getFloatTimeDomainData(samples);
                    const level = Math.max(...samples.map(Math.abs));
                    high = Math.max(high, level);
                    $('level').value = level;
                    animation = requestAnimationFrame(tick);
                }
                tick();
                status('Speak for five seconds. This check stays on your device.');
                setTimeout(() => {
                    if (n === generation) {
                        stopMic();
                        status(
                            high > 0.01
                                ? 'Microphone signal detected.'
                                : 'No sound detected. Check your input or continue by typing.',
                        );
                    }
                }, 5000);
            } catch {
                if (n === generation) {
                    stopMic();
                    status('Microphone unavailable. Check permissions or use text.');
                }
            }
        };
        $('testCamera').onclick = async () => {
            if (preview) {
                preview.getTracks().forEach((t) => t.stop());
                preview = null;
                $('camera').hidden = true;
                return;
            }
            const n = generation;
            $('testCamera').disabled = true;
            try {
                const video = await navigator.mediaDevices.getUserMedia({ video: true });
                if (n !== generation || !$('camera') || !pop.open) {
                    video.getTracks().forEach((t) => t.stop());
                    return;
                }
                preview = video;
                $('camera').hidden = false;
                $('camera').srcObject = video;
            } catch {
                status('Camera unavailable. Video is optional.');
            } finally {
                if ($('testCamera')) $('testCamera').disabled = false;
            }
        };
    }
    function controls(d, path, device, refresh) {
        $('speakQuestion').onclick = () => read(d, path);
        if (automatic) delay = setTimeout(() => read(d, path), d.turns.length ? 280 : 620);
        $('answerBox').addEventListener('input', stopSpeech);
        $('interrupt').onclick = () => {
            stopSpeech();
            status('Playback stopped.');
        };
        if (!$('recordVoice')) return;
        const input = $('answerBox');
        const btn = $('recordVoice');
        const cancel = $('voiceMute');
        let finish;
        cancel.onclick = () => {
            mute();
            status('Microphone off. Reconnect before dictating again.');
            btn.disabled = true;
        };
        btn.onclick = async () => {
            if (recording) {
                finish?.();
                return;
            }
            stopSpeech();
            const n = ++generation;
            btn.disabled = true;
            cancel.disabled = false;
            pop.querySelector('[type=submit]').disabled = true;
            const failed = () => {
                if (n !== generation) return;
                mute();
                btn.disabled = true;
                status('Voice disconnected. Reconnecting…');
                refresh()
                    .then(() => {
                        if (btn.isConnected) {
                            btn.disabled = false;
                            status('Microphone off. Retry dictation or type.');
                        }
                    })
                    .catch(() => status('Reopen the session to reconnect. Copy any unsent text first.'));
            };
            try {
                status('Connecting microphone…');
                const src = await acquire(n, device);
                await audio.audioWorklet.addModule('/pcm.js');
                if (n !== generation) return;
                const ticket = await api(path + '/ticket', { item: d.id, version: d.version });
                d.version = ticket.version;
                if (n !== generation) return;
                const url = new URL('/api/v1' + path + '/' + d.id + '/voice', location.href);
                url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
                const ws = (socket = new WebSocket(url));
                const node = new AudioWorkletNode(audio, 'interview-input');
                let sent = 0,
                    ack = 0,
                    ended = false;
                ws.onopen = () => ws.send(ticket.ticket);
                ws.onclose = failed;
                ws.onerror = failed;
                finish = () => {
                    if (ended) return;
                    ended = true;
                    stopMic();
                    btn.disabled = true;
                    if (sent === 0) return failed();
                    const tail = new DataView(new ArrayBuffer(4));
                    tail.setUint32(0, sent);
                    ws.send(tail);
                    status('Microphone off. Transcribing…');
                };
                node.port.onmessage = (event) => {
                    if (ended || n !== generation) return;
                    if (sent - ack >= 12 || ws.readyState !== 1) return failed();
                    const packet = new Uint8Array(4 + event.data.byteLength);
                    new DataView(packet.buffer).setUint32(0, sent++);
                    packet.set(new Uint8Array(event.data.buffer), 4);
                    ws.send(packet);
                    if (sent >= 120) finish();
                };
                ws.onmessage = (event) => {
                    if (n !== generation) return;
                    const msg = JSON.parse(event.data);
                    if (msg.version) {
                        d.version = msg.version;
                        src.connect(node);
                        node.connect(audio.destination);
                        recording = true;
                        btn.disabled = false;
                        btn.textContent = 'Finish dictation';
                        status('Listening for up to 30 seconds. Mute discards this recording.');
                    } else if (Number.isInteger(msg.ack)) ack = msg.ack + 1;
                    else if (msg.text) {
                        mute();
                        btn.disabled = false;
                        input.value = (input.value + ' ' + msg.text).trim();
                        status('Check the transcript before submitting.');
                    }
                };
                setTimeout(failed, 72000);
            } catch {
                failed();
            }
        };
    }
    window.addEventListener('pagehide', leave);
    window.addEventListener('offline', leave);
    return { preferences, enter, leave, deviceSetup, controls };
})();
