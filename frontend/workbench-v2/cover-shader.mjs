// Cover (home) background shader for the front desk (#863). Presentation only: no data, no network, no store access.
// A low-contrast flowing-noise field with a faint floor grid and the accent glow, drawn with plain WebGL 1 (no CDN,
// no Three.js) on a canvas behind the cover text. It runs only while the cover is shown: stop() cancels the frame
// loop, loses the WebGL context and removes the canvas. Fallbacks keep the original CSS look (.ui-glow):
// - no WebGL (or shader compile failure): nothing is inserted, data-shader="off";
// - prefers-reduced-motion: one static frame, no animation loop;
// - hidden tab: the loop pauses until the page is visible again.
// GPU load is kept low by drawing at reduced resolution (RENDER_SCALE) and at most MAX_FPS frames per second.

export const RENDER_SCALE = 0.5;
export const MAX_FPS = 30;
const STATIC_TIME = 12.0;

const VERT = `attribute vec2 p;void main(){gl_Position=vec4(p,0.0,1.0);}`;

// Colours follow tokens.css: --bg #141413, --accent #d97757, --inferred #6a9bcc, --grid #232220.
export const FRAG = `precision mediump float;
uniform vec2 uRes;uniform float uTime;
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);vec2 u=f*f*(3.0-2.0*f);
  return mix(mix(h(i),h(i+vec2(1.0,0.0)),u.x),mix(h(i+vec2(0.0,1.0)),h(i+vec2(1.0,1.0)),u.x),u.y);}
float fbm(vec2 p){float v=0.0,a=0.5;for(int i=0;i<5;i++){v+=a*n(p);p=p*2.03+vec2(1.7,9.2);a*=0.5;}return v;}
void main(){
  vec2 uv=gl_FragCoord.xy/uRes;float asp=uRes.x/uRes.y;vec2 q=vec2((uv.x-0.5)*asp,uv.y-0.5);
  float t=uTime*0.045;
  vec2 w=vec2(fbm(q*1.6+vec2(t,-t*0.7)),fbm(q*1.6+vec2(-t*0.6,t)+4.1));
  float f=fbm(q*2.2+w*1.4+vec2(0.0,t*0.5));
  vec3 bg=vec3(0.078,0.078,0.075),acc=vec3(0.851,0.467,0.341),blu=vec3(0.416,0.608,0.8),grid=vec3(0.18,0.176,0.165);
  vec3 col=bg;
  col+=acc*smoothstep(0.45,0.95,f)*0.10;
  col+=blu*smoothstep(0.55,1.0,w.y)*0.035;
  vec2 g0=vec2(0.5,0.78);float d=length((uv-g0)*vec2(asp,1.0));
  col+=acc*exp(-d*d*3.2)*0.13*(0.85+0.15*sin(uTime*0.35));
  float floorY=0.34-uv.y;
  if(floorY>0.0){float z=0.22/floorY;vec2 gp=vec2((uv.x-0.5)*asp*z*5.0,z*2.0+uTime*0.12);
    vec2 px=vec2(asp*z*5.0/uRes.x,0.44/(floorY*floorY)/uRes.y);
    vec2 gl=(0.5-abs(fract(gp)-0.5))/(px*1.25);float line=1.0-min(min(gl.x,gl.y),1.0);
    col+=grid*line*smoothstep(0.0,0.3,floorY)*smoothstep(0.5,0.0,max(px.x,px.y))*0.65;}
  float vig=smoothstep(1.25,0.35,length(q*vec2(0.9,1.2)));col=mix(bg,col,vig);
  col+=(h(gl_FragCoord.xy+fract(uTime))-0.5)*0.008;
  gl_FragColor=vec4(col,1.0);}
`;

function compile(gl, type, src) {
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { gl.deleteShader(s); return null; }
  return s;
}

// win/doc are injectable for tests. Returns {start, stop, destroy, get state}.
export function createCoverShader({host, win = globalThis, doc = globalThis.document} = {}) {
  let canvas = null, gl = null, uRes = null, uTime = null, raf = 0, running = false, lastDraw = -Infinity, t0 = 0;
  let state = 'idle';
  const mq = win.matchMedia?.('(prefers-reduced-motion: reduce)') ?? null;
  const reduced = () => Boolean(mq?.matches);
  const setState = s => { state = s; if (host?.dataset) host.dataset.shader = s; };

  function size() {
    if (!canvas) return;
    const w = Math.max(1, Math.round((canvas.clientWidth || host?.clientWidth || 1) * RENDER_SCALE));
    const h = Math.max(1, Math.round((canvas.clientHeight || host?.clientHeight || 1) * RENDER_SCALE));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  }
  function draw(seconds) {
    if (!gl) return;
    size(); gl.viewport(0, 0, canvas.width, canvas.height);
    gl.uniform2f(uRes, canvas.width, canvas.height); gl.uniform1f(uTime, seconds);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function frame(now) {
    raf = 0;
    if (!running || !gl) return;
    if (now - lastDraw >= 1000 / MAX_FPS - 1) { lastDraw = now; draw((now - t0) / 1000); }
    raf = win.requestAnimationFrame(frame);
  }
  function loop() {
    if (raf) { win.cancelAnimationFrame?.(raf); raf = 0; }
    if (!running || !gl) return;
    if (reduced()) { draw(STATIC_TIME); setState('static'); return; }
    if (doc?.visibilityState === 'hidden') { setState('paused'); return; }
    setState('on'); raf = win.requestAnimationFrame(frame);
  }
  const onVisibility = () => loop();
  const onMotion = () => loop();
  const onResize = () => { if (running && reduced()) draw(STATIC_TIME); };

  function init() {
    if (!host || !doc?.createElement || typeof win.requestAnimationFrame !== 'function') return false;
    canvas = doc.createElement('canvas');
    canvas.className = 'ui-cover-shader'; canvas.setAttribute('aria-hidden', 'true');
    const opts = {alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'low-power', preserveDrawingBuffer: false};
    let ctx = null;
    try { ctx = canvas.getContext('webgl', opts) ?? canvas.getContext('experimental-webgl', opts); } catch { ctx = null; }
    if (!ctx) { canvas = null; return false; }
    const vs = compile(ctx, ctx.VERTEX_SHADER, VERT), fs = compile(ctx, ctx.FRAGMENT_SHADER, FRAG);
    const prog = vs && fs ? ctx.createProgram() : null;
    if (prog) { ctx.attachShader(prog, vs); ctx.attachShader(prog, fs); ctx.linkProgram(prog); }
    if (!prog || !ctx.getProgramParameter(prog, ctx.LINK_STATUS)) { ctx.getExtension?.('WEBGL_lose_context')?.loseContext(); canvas = null; return false; }
    ctx.useProgram(prog);
    const buf = ctx.createBuffer(); ctx.bindBuffer(ctx.ARRAY_BUFFER, buf);
    ctx.bufferData(ctx.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), ctx.STATIC_DRAW);
    const loc = ctx.getAttribLocation(prog, 'p'); ctx.enableVertexAttribArray(loc); ctx.vertexAttribPointer(loc, 2, ctx.FLOAT, false, 0, 0);
    uRes = ctx.getUniformLocation(prog, 'uRes'); uTime = ctx.getUniformLocation(prog, 'uTime');
    gl = ctx;
    canvas.addEventListener?.('webglcontextlost', e => { e.preventDefault?.(); if (running) stop(); });
    host.prepend(canvas);
    return true;
  }

  function start() {
    if (running) return state;
    if (!init()) { setState('off'); return state; }
    running = true; t0 = win.performance?.now?.() ?? Date.now(); lastDraw = -Infinity;
    doc.addEventListener?.('visibilitychange', onVisibility);
    mq?.addEventListener?.('change', onMotion);
    win.addEventListener?.('resize', onResize);
    loop();
    return state;
  }
  function stop() {
    running = false;
    if (raf) { win.cancelAnimationFrame?.(raf); raf = 0; }
    doc?.removeEventListener?.('visibilitychange', onVisibility);
    mq?.removeEventListener?.('change', onMotion);
    win.removeEventListener?.('resize', onResize);
    if (gl) { try { gl.getExtension?.('WEBGL_lose_context')?.loseContext(); } catch { /* already lost */ } }
    gl = null; uRes = null; uTime = null;
    canvas?.remove?.(); canvas = null;
    if (state !== 'off') setState('idle');
    return state;
  }
  return {start, stop, destroy: stop, get state() { return state; }, get canvas() { return canvas; }};
}
