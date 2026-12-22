'use strict';
// Frame 16 kHz mono samples for the authenticated, single-turn voice connection.
class InterviewInput extends AudioWorkletProcessor {
    constructor() {
        super();
        this.buffer = new Int16Array(4000);
        this.count = 0;
        this.frames = 0;
    }
    process(inputs) {
        const channel = inputs[0]?.[0];
        if (!channel) return true;
        for (const sample of channel) {
            this.buffer[this.count++] = Math.round(Math.max(-1, Math.min(1, sample)) * 32767);
            if (this.count === this.buffer.length) {
                this.port.postMessage(this.buffer);
                this.count = 0;
                if (++this.frames === 120) return false;
            }
        }
        return true;
    }
}
registerProcessor('interview-input', InterviewInput);
