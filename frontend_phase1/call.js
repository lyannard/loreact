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
        window.speechSynthesis?.cancel();
        preview?.getTracks().forEach((track) => track.stop());
        preview = null;
    }
    function leave() {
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
    function speak(text) {
        const synth = window.speechSynthesis;
        if (!synth) return status('Speech playback is unavailable.');
        synth.cancel();
        const voices = synth.getVoices().filter((v) => v.localService);
        const voice = voices.find((v) => v.lang.startsWith('en')) || voices[0];
        if (!voice) return status('No local speech voice is available. Read the question above.');
        const speech = new SpeechSynthesisUtterance(text);
        speech.voice = voice;
        speech.lang = voice.lang;
        synth.speak(speech);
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
        $('testVoice').onclick = () => speak('Loreact speaker check.');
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
        $('speakQuestion').onclick = () => speak(d.question);
        $('interrupt').onclick = () => window.speechSynthesis?.cancel();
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
            window.speechSynthesis?.cancel();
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
    return { enter, leave, deviceSetup, controls };
})();
