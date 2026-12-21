/* Liquid field: adapted from the user-supplied React Bits Grainient noise/drift shader.
   Single low-resolution pass, stationary halftone in CSS, no React dependency. */
(() => {
    const host = document.querySelector('.ink-field'), canvas = host.querySelector('canvas');
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'low-power' });
    function fallback() {
        host.insertAdjacentHTML('beforeend', `<svg class="liquid-fallback" viewBox="0 0 1200 760" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="liquidBase" x1="0" y1="0" x2=".85" y2="1"><stop offset="0" stop-color="var(--fluid-a)"/><stop offset=".52" stop-color="var(--fluid-b)"/><stop offset="1" stop-color="var(--fluid-c)" stop-opacity=".12"/></linearGradient><linearGradient id="liquidFold" x1="0" y1="0" x2="1" y2=".8"><stop offset="0" stop-color="var(--fluid-c)" stop-opacity=".68"/><stop offset=".55" stop-color="var(--fluid-b)" stop-opacity=".2"/><stop offset="1" stop-color="var(--fluid-a)" stop-opacity="0"/></linearGradient></defs><path fill="url(#liquidBase)" id="fluid-body"/><path fill="url(#liquidFold)" id="fluid-fold"/></svg>`);
        const a = host.querySelector('#fluid-body'), b = host.querySelector('#fluid-fold');
        let time = 0, raf = 0, prev = 0, visible = true, x = 0, y = 0, tx = 0, ty = 0;
        function draw() { const s = Math.sin(time), c = Math.cos(time * .8), u = Math.sin(time * .61); a.setAttribute('d', `M-100 -100 H1250 V${115 + 65 * c} C${1030 + 90 * s} ${130 + 55 * u},${900 + 90 * c} ${80 + 70 * s},${770 + 70 * u} ${160 + 90 * c} S${700 + 110 * s} ${410 + ty},${490 + x} ${390 + 55 * s + ty} S${120 + 40 * c} ${580 + 70 * u},-100 ${450 + 85 * c} Z`); b.setAttribute('d', `M-100 -100 H${650 + 110 * c} C${470 + 100 * s} ${80 + 60 * u},${840 + 120 * c} ${170 + ty},${520 + x} ${270 + 60 * c} S${210 + 80 * s} ${330 + 50 * u},-100 ${390 + 50 * c} Z`); }
        function frame(now) { raf = 0; if (!visible || document.hidden || motion.matches)
            return; if (now - prev >= 40) {
            time += .014;
            x += (tx - x) * .08;
            y += (ty - y) * .08;
            draw();
            prev = now;
        } wake(); }
        function wake() { if (!raf && visible && !document.hidden && !motion.matches)
            raf = requestAnimationFrame(frame); }
        function pause() { cancelAnimationFrame(raf); raf = 0; prev = 0; }
        window.addEventListener('pointermove', e => { if (!visible || motion.matches || e.pointerType === 'touch')
            return; tx = (e.clientX / innerWidth - .5) * 110; ty = Math.max(-70, Math.min(70, ((e.clientY + scrollY) / host.clientHeight - .5) * 110)); }, { passive: true });
        document.documentElement.addEventListener('pointerleave', () => { tx = ty = 0; });
        new IntersectionObserver(([e]) => { visible = e.isIntersecting; visible ? wake() : pause(); }).observe(host);
        document.addEventListener('visibilitychange', () => document.hidden ? pause() : wake());
        motion.addEventListener('change', () => { pause(); wake(); });
        host.classList.add('fallback-ready');
        draw();
        wake();
    }
    if (!gl) {
        fallback();
        return;
    }
    const vertex = `#version 300 es
out vec2 vUv;
void main(){vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));vUv=p;gl_Position=vec4(p*2.-1.,0.,1.);}`;
    const frag = `#version 300 es
precision highp float;
in vec2 vUv;out vec4 outColor;
uniform float t,aspect,theme,stir;
uniform vec2 pointer,velocity;
vec2 hash2(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.103, 0.0973));
  q += dot(q, q.yzx + 33.33);
  return fract((q.xx + q.yz) * q.zy) * 2.0 - 1.0;
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  float a = dot(hash2(i), f);
  float b = dot(hash2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
  float c = dot(hash2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
  float d = dot(hash2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));
  return 0.5 + 0.5 * mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

vec2 drift(vec2 p, float t) {
  vec2 w1 = vec2(
    noise(p * 0.85 + vec2(t * 0.11, t * 0.07)),
    noise(p * 0.85 + vec2(4.1, 1.7) - vec2(t * 0.08, t * 0.12))
  );
  vec2 w2 = vec2(
    noise(p * 1.55 + w1 * 1.8 + vec2(1.3, 7.1) + t * 0.05),
    noise(p * 1.55 + w1 * 1.8 + vec2(6.4, 2.2) - t * 0.06)
  );
  return (w1 - 0.5) * 1.1 + (w2 - 0.5) * 0.55;
}


void main(){
 vec2 uv=vec2(vUv.x,1.-vUv.y);
 vec2 p=(uv-.5)*vec2(aspect,1.);
 vec2 d=p-pointer;
 p-=velocity*stir*exp(-dot(d,d)*4.5)*.20;
 vec2 w=p+drift(p*1.65+vec2(3.7,1.9),t)*1.28;
 float f=w.y+.30*w.x+.22*sin(w.x*2.4+t*.27)+.17*sin(w.x*4.1-w.y*1.7-t*.22);
 float body=1.-smoothstep(-.48,.32,f);
 float fold=smoothstep(.13,.65,noise(w*2.8+vec2(t*.09,4.)));
 float edge=exp(-pow((f+.18)*5.8,2.));
 vec3 paper=mix(vec3(.969,.969,.961),vec3(.063,.063,.063),theme);
 vec3 amber=mix(vec3(.91,.66,.40),vec3(.36,.19,.082),theme);
 vec3 pale=mix(vec3(.98,.87,.70),vec3(.20,.15,.115),theme);
 vec3 shade=mix(vec3(.79,.65,.51),vec3(.10,.12,.15),theme);
 vec3 liquid=mix(amber,pale,fold);liquid=mix(liquid,shade,edge*.34);
 vec3 color=mix(paper,liquid,body*.94);
 outColor=vec4(color,1.);
}`;
    function shader(type, source) { const s = gl.createShader(type); gl.shaderSource(s, source); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
        gl.deleteShader(s);
        return null;
    } return s; }
    const v = shader(gl.VERTEX_SHADER, vertex), f = shader(gl.FRAGMENT_SHADER, frag);
    if (!v || !f) {
        fallback();
        return;
    }
    const program = gl.createProgram();
    gl.attachShader(program, v);
    gl.attachShader(program, f);
    gl.linkProgram(program);
    gl.deleteShader(v);
    gl.deleteShader(f);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        fallback();
        return;
    }
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    gl.useProgram(program);
    const u = Object.fromEntries(['t', 'aspect', 'theme', 'stir', 'pointer', 'velocity'].map(n => [n, gl.getUniformLocation(program, n)]));
    let raf = 0, last = 0, paint = 0, time = 2, visible = true, lost = false, theme = document.documentElement.dataset.theme === 'dark' ? 1 : 0;
    let px = 0, py = 0, tx = 0, ty = 0, vx = 0, vy = 0, strength = 0, inside = false, aspect = 1;
    function resize() { const w = host.clientWidth, h = host.clientHeight; if (!w || !h)
        return; aspect = w / h; const scale = Math.min(.85, Math.sqrt(360000 / (w * h))); canvas.width = Math.max(1, Math.round(w * scale)); canvas.height = Math.max(1, Math.round(h * scale)); gl.viewport(0, 0, canvas.width, canvas.height); draw(); wake(); }
    function draw() { if (lost)
        return; gl.uniform1f(u.t, time); gl.uniform1f(u.aspect, aspect); gl.uniform1f(u.theme, theme); gl.uniform1f(u.stir, strength); gl.uniform2f(u.pointer, px, py); gl.uniform2f(u.velocity, vx, vy); gl.drawArrays(gl.TRIANGLES, 0, 3); host.classList.add('liquid-ready'); }
    function frame(now) {
        raf = 0;
        if (!visible || document.hidden || lost)
            return;
        const goal = document.documentElement.dataset.theme === 'dark' ? 1 : 0;
        const dt = last ? Math.min(.08, (now - last) / 1000) : .033;
        last = now;
        theme = motion.matches ? goal : theme + (goal - theme) * (1 - Math.exp(-dt * 12));
        if (Math.abs(theme - goal) < .001)
            theme = goal;
        if (!motion.matches) {
            time += dt * .36;
            const k = 1 - Math.exp(-dt * 7);
            vx += (Math.max(-.7, Math.min(.7, (tx - px) * 3)) - vx) * k;
            vy += (Math.max(-.7, Math.min(.7, (ty - py) * 3)) - vy) * k;
            px += (tx - px) * k;
            py += (ty - py) * k;
            strength += ((inside ? 1 : 0) - strength) * k;
        }
        else
            strength = 0;
        if (now - paint >= 32 || motion.matches) {
            draw();
            paint = now;
        }
        if (!motion.matches || theme !== goal)
            wake();
    }
    function wake() { if (!raf && visible && !document.hidden && !lost)
        raf = requestAnimationFrame(frame); }
    function pause() { cancelAnimationFrame(raf); raf = 0; last = 0; }
    window.addEventListener('pointermove', e => { if (motion.matches || !visible || e.pointerType === 'touch')
        return; const y = e.clientY + scrollY; inside = y >= 0 && y <= host.clientHeight; tx = (e.clientX / host.clientWidth - .5) * aspect; ty = y / host.clientHeight - .5; }, { passive: true });
    document.documentElement.addEventListener('pointerleave', () => inside = false);
    new ResizeObserver(resize).observe(host);
    new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible)
        wake();
    else {
        inside = false;
        pause();
    } }).observe(host);
    new MutationObserver(() => { if (motion.matches) {
        theme = document.documentElement.dataset.theme === 'dark' ? 1 : 0;
        draw();
    } wake(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    document.addEventListener('visibilitychange', () => { if (document.hidden)
        pause();
    else
        wake(); });
    motion.addEventListener('change', () => { pause(); wake(); });
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); lost = true; pause(); host.classList.remove('liquid-ready'); fallback(); });
    resize();
    wake();
})();
