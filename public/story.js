// Overview scroll story, one pinned canvas of triangle particles. It opens on a 3D brain, zooms into the
// tumour, then re-forms for each stage of the pipeline (M1 -> M2 -> M3 -> M5 -> gate -> case file -> agent).
// Each stage is a function giving every particle a target; the drawing glides towards the scroll position
// and particles move in a staggered wave. All numbers are the saved example case NS-00421 (synthetic).
// Reduced motion: stages switch in place.
(() => {
const box = document.getElementById('story'), cv = document.getElementById('story-cv');
if (!box || !cv) return;
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const caps = [...box.querySelectorAll('.st-cap')], dots = [...box.querySelectorAll('.st-nav li')];
const C = { v: '#8052ff', vl: '#a58bff', a: '#ffb829', t: '#2fbf9f', m: '#e05cff', w: '#ffffff', b: '#5b7cff' };
const PAL = [C.v, C.v, C.vl, C.a, C.t, C.m, C.b];
const N_STAGES = caps.length;
const T = [0.42, 0.22, 0.3];                           // tumour centre in brain model space (right hemisphere)

let seed = 7; const R = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
function surface() {                                   // a point on a brain-like surface
  for (;;) {
    const u = R() * 2 - 1, th = R() * 6.28, s = Math.sqrt(1 - u * u);
    let x = s * Math.cos(th), y = u, z = s * Math.sin(th);
    const roll = R();
    if (roll < 0.84) {
      const side = x >= 0 ? 1 : -1, fold = 1 + 0.05 * Math.sin(9 * y + 4 * z) * Math.sin(7 * z - 3 * x);
      x = side * (0.06 + Math.abs(x) * 0.44) * fold; y = y * 0.6 * fold + 0.1; z = z * fold;
      if (y < 0.1) y = 0.1 + (y - 0.1) * 0.7;
      if (y < -0.12 && z < -0.25) continue;
      if (y < -0.05 && z > 0.05 && z < 0.55) y -= 0.08 * Math.abs(x) / 0.5;
    } else if (roll < 0.96) { x *= 0.4; y = y * 0.18 - 0.36; z = z * 0.26 - 0.62; }
    else { x *= 0.1; y = y * 0.3 - 0.6; z = z * 0.1 - 0.32; }
    return [x, y, z];
  }
}
let P = [], WIDE = true;
function build(n) {
  seed = 7; P = [];
  for (let i = 0; i < n; i++) {
    const p = { a: R(), b: R(), c: R(), rot: R() * 6.28, sz: 0.6 + R() * 0.7, tum: i < n * 0.32, col: PAL[(R() * PAL.length) | 0] };
    p.s = surface();                                   // where it sits on the brain
    const u = R() * 2 - 1, th = R() * 6.28, q = Math.sqrt(1 - u * u), r = 0.16 * Math.cbrt(R());
    p.r = r; p.k = [T[0] - 0.04 + r * q * Math.cos(th), T[1] + r * u, T[2] + r * q * Math.sin(th)]; // inside the tumour
    P.push(p);
  }
}
// rotate about y, then x, perspective; returns [x, y, depth 0..1] in model units
function proj(v, ay, ax) {
  const sy = Math.sin(ay), cy = Math.cos(ay), sx = Math.sin(ax), cx = Math.cos(ax);
  let x = v[0] * cy + v[2] * sy, z = -v[0] * sy + v[2] * cy, y = v[1];
  const y2 = y * cx - z * sx; z = y * sx + z * cx; y = y2;
  const k = 2.6 / (2.6 - z); return [x * k, -y * k, (z + 1) / 2];
}
const TC3 = [T[0] - 0.04, T[1], T[2]], FACE = -1.2, TILT = 0.12, TP = proj(TC3, FACE, TILT);
// brain position/size and where the lifted-out tumour floats, in drawing units
const lay = () => WIDE ? { s: 0.98, bx: 0.12, tx: 0.86, ty: -0.4, k: 2.2 } : { s: 1.0, bx: -0.3, tx: 0.6, ty: -0.52, k: 2.3 };
const segCol = r => r < 0.039 ? C.m : r < 0.089 ? C.a : C.t;   // areas ~ 3.1 : 12.4 : 34.7 cc
const halo = (p, t) => { const ang = p.a * 6.28 + t * 0.025, r = 1.22 + p.b * 0.25; return [Math.cos(ang) * r * 1.15, Math.sin(ang) * r * 0.82, C.v, 0.07, 0.7]; };

const STAGES = [
  // 0 intro: the whole brain, swaying around a side view
  (p, t) => { const [x, y, d] = proj(p.s, -1.25 + (RM ? 0 : 0.45 * Math.sin(t * 0.15)), 0.22); return [x * 1.45 + (WIDE ? 0.3 : 0.05), y * 1.45, p.col, 0.2 + 0.65 * d, 0.85]; },
  // 1 the scan: the brain stays; the tumour is lifted out of it, enlarged, beside it
  (p, t) => { const L = lay();
    if (p.tum) { const [x, y] = proj([p.k[0] - TC3[0], p.k[1] - TC3[1], p.k[2] - TC3[2]], FACE + (RM ? 0 : 0.35 * Math.sin(t * 0.2)), TILT); // turns on its own centre
      return [x * L.k + L.tx, y * L.k + L.ty, C.w, 0.85 - p.r * 2.5, 0.8]; }
    const [x, y, d] = proj(p.s, FACE, TILT); return [x * L.s + L.bx, y * L.s, p.col, 0.2 + 0.5 * d, 0.85]; },
  // 2 M1: the lifted-out tumour as a flat slice: necrotic core, enhancing rim, edema
  (p) => { const L = lay();
    if (p.tum) { const ang = p.b * 6.28, r = 0.16 * Math.sqrt(p.a);   // even over the slice's area
      return [Math.cos(ang) * r * L.k + L.tx, Math.sin(ang) * r * L.k + L.ty, segCol(r), 0.95, 0.85]; }
    const [x, y, d] = proj(p.s, FACE, TILT); return [x * L.s + L.bx, y * L.s, p.col, 0.1 + 0.22 * d, 0.85]; },
  // 2 M2: tumour density against distance from the centre, scan 1 (violet) vs scan 2 (amber)
  (p, t) => {
    if (!p.tum) return halo(p, t);
    const two = p.b > 0.5, x = -0.85 + 1.7 * p.a, edge = two ? 0.25 : 0.05;
    const u = 1 / (1 + Math.exp((x - edge) / 0.12));
    return [x, 0.55 - 1.05 * u + (p.c - 0.5) * 0.04, two ? C.a : C.v, two ? 0.95 : 0.6, 0.75];
  },
  // 3 M3: three bars, lengths are the class probabilities
  (p, t) => {
    if (!p.tum) return halo(p, t);
    const k = p.a < 0.67 ? 0 : p.a < 0.88 ? 1 : 2, L = [0.67, 0.21, 0.12][k];
    return [-0.75 + 1.5 * L * p.b, -0.38 + k * 0.42 + (p.c - 0.5) * 0.12, [C.a, C.v, C.t][k], 0.95, 0.8];
  },
  // 4 M5: cfDNA double helix
  (p, t) => {
    if (!p.tum && p.c > 0.35) return halo(p, t);
    const s = p.a, ph = s * 4 * 6.28 + t * 0.3, strand = p.b < 0.5 ? 0 : Math.PI, x = -0.9 + 1.8 * s;
    if (p.c < 0.08) { const k = Math.round(s * 24) / 24, ph2 = k * 4 * 6.28 + t * 0.3, y1 = Math.sin(ph2) * 0.32, y2 = Math.sin(ph2 + Math.PI) * 0.32; return [-0.9 + 1.8 * k, y1 + (y2 - y1) * p.b, C.w, 0.35, 0.5]; }
    const z = Math.cos(ph + strand);
    return [x, Math.sin(ph + strand) * 0.32, p.c > 0.9 ? C.a : (strand ? C.t : C.v), 0.35 + 0.6 * (z + 1) / 2, 0.8];
  },
  // 5 gate: imaging and cfDNA streams meet at the gate, one stream continues to the agent
  (p, t) => {
    if (!p.tum && p.c > 0.4) return halo(p, t);
    const q = (p.b + t * 0.045) % 1, top = p.a < 0.5, spread = (p.c - 0.5) * 0.08;
    if (q < 0.5) { const k = q / 0.5; return [-0.95 + 0.95 * k, (top ? -0.55 : 0.55) * (1 - k) + spread, top ? C.v : C.t, 0.9, 0.8]; }
    const k = (q - 0.5) / 0.5; return [0.95 * k, spread * 1.5, C.a, 0.95, 0.8];
  },
  // 6 case file: rows of one JSON document
  (p, t) => {
    if (!p.tum && p.c > 0.45) return halo(p, t);
    const k = Math.floor(p.a * 8), L = [0.5, 0.35, 0.45, 1.1, 1.0, 1.05, 0.9, 0.8][k];
    return [-0.35 + L * p.b, -0.62 + k * 0.175 + (p.c - 0.5) * 0.05, C.v, 0.8, 0.7];
  },
  // 7 agent: orb in the middle, four sources, searches travelling out and back
  (p, t) => {
    if (p.tum) { const n = p.a * 2 - 1, r = Math.sqrt(1 - n * n), ang = p.b * 6.28 + t * 0.15, z = r * Math.sin(ang);
      return [r * Math.cos(ang) * 0.3, n * 0.3, C.v, 0.4 + 0.5 * (z + 1) / 2, 0.7]; }
    const k = Math.floor(p.b * 4), sx = [-0.85, 0.85, -0.85, 0.85][k], sy = [-0.6, -0.6, 0.6, 0.6][k];
    if (p.c < 0.5) { const r = 0.1 * Math.sqrt(p.a), ang = p.a * 40; return [sx + r * Math.cos(ang), sy + r * Math.sin(ang), C.vl, 0.8, 0.7]; }
    if (p.c < 0.62) { const q = (p.a + t * 0.06) % 1, out = q < 0.5, k2 = out ? q * 2 : 2 - q * 2; return [sx * k2, sy * k2, out ? C.v : C.a, 0.9, 0.6]; }
    return halo(p, t);
  },
];

// labels drawn on the canvas per stage (fade with the stage weight)
function labels(k, ctx, X, Y, S) {
  ctx.font = '500 12px "Inter Tight",system-ui,sans-serif'; ctx.fillStyle = '#bdbdbd';
  const tag = (x, y, txt, col) => {             // keep every label inside the canvas
    ctx.fillStyle = col || '#bdbdbd'; const w = ctx.measureText(txt).width, al = ctx.textAlign === 'center' ? w / 2 : 0;
    ctx.fillText(txt, Math.max(8 + al, Math.min(W - 8 - w + al, X(x))), Y(y)); };
  if (k === 1 || k === 2) {                         // where the tumour sits in the brain -> the lifted-out copy
    const L = lay(), ox = TP[0] * L.s + L.bx, oy = TP[1] * L.s, rr = 0.16 * L.k;
    ctx.strokeStyle = C.a; ctx.lineWidth = 1; ctx.setLineDash([4, 5]);
    ctx.beginPath(); ctx.arc(X(ox), Y(oy), 0.07 * S, 0, 7); ctx.moveTo(X(ox) + 0.07 * S * 0.7, Y(oy) - 0.07 * S * 0.7);
    ctx.lineTo(X(L.tx - rr * 0.72), Y(L.ty + rr * 0.72)); ctx.stroke(); ctx.setLineDash([]);
    if (k === 1) tag(L.tx - rr, L.ty - rr - 0.1, 'bright region on the follow-up scan', '#ffffff');
    else [['necrotic core · 3.1 cc', C.m], ['enhancing tumour · 12.4 cc', C.a], ['edema · 34.7 cc', C.t]].forEach(([s, col], i) => tag(L.tx - rr, L.ty + rr + 0.18 + i * 0.13, s, col));
  }
  if (k === 3) { tag(-0.85, -0.62, 'tumour density', '#9a9a9a'); tag(0.45, 0.72, 'distance from the centre →', '#9a9a9a'); tag(-0.2, 0.05, 'scan 1', C.v); tag(0.35, -0.05, 'scan 2, 56 days later', C.a); }
  if (k === 4) { [['true progression 0.67', C.a], ['treatment working 0.21', C.v], ['treatment failing 0.12', C.t]].forEach(([s, col], i) => tag(-0.75, -0.48 + i * 0.42, s, col)); }
  if (k === 5) { tag(-0.9, -0.5, 'tumour DNA in a blood sample', '#9a9a9a'); tag(-0.9, 0.55, 'amber: methylation marks the classifier reads', C.a); }
  if (k === 6) { tag(-0.95, -0.66, 'imaging: true progression', C.v); tag(-0.95, 0.72, 'cfDNA: GBM, IDH-wildtype', C.t); tag(0.45, -0.1, 'to the agent', C.a);
    ctx.strokeStyle = '#ffffff55'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(X(0), Y(-0.75)); ctx.lineTo(X(0), Y(-0.1)); ctx.moveTo(X(0), Y(0.1)); ctx.lineTo(X(0), Y(0.75)); ctx.stroke(); }
  if (k === 7) { ctx.font = '400 12px "JetBrains Mono",ui-monospace,monospace';
    ['"patient_id"', '"scan_number"', '"path"', '"m1"', '"m2"', '"m3"', '"m5"', '"consensus"'].forEach((s, i) => tag(-0.95, -0.6 + i * 0.175, s, C.a));
    tag(-1.02, -0.78, '{', '#9a9a9a'); tag(-1.02, 0.83, '}', '#9a9a9a'); }
  if (k === 8) { [['PubMed', -0.85, -0.78], ['ClinicalTrials.gov', 0.85, -0.78], ['Europe PMC', -0.85, 0.83], ['Review library', 0.85, 0.83]].forEach(([s, x, y]) => {
      ctx.textAlign = 'center'; tag(x, y, s, '#ffffff'); ctx.textAlign = 'left'; }); }
}

let W = 0, H = 0, ctx, dpr = 1, small = null;
function size() {
  dpr = Math.min(devicePixelRatio || 1, 2);
  const r = cv.getBoundingClientRect(); W = r.width; H = r.height;
  cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  ctx = cv.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const s = W < 760; if (s !== small) { small = s; build(s ? 800 : 1500); }
}

let cur = 0, last = 0;
function target() {                                    // stage position from the scroll, 0 .. N_STAGES
  const r = box.getBoundingClientRect(), run = r.height - innerHeight;
  return Math.min(N_STAGES - 1, Math.max(0, (-r.top / Math.max(1, run)) * (N_STAGES - 1) * 1.08));
}
const smooth = x => x * x * (3 - 2 * x);
let shown = -1;
function frame(t) {
  const goal = target(), dt = Math.min(0.1, Math.max(0, t - last)); last = t;
  cur = RM ? Math.round(goal) : cur + (goal - cur) * (1 - Math.exp(-dt * 2.2)); // glide, don't jump
  if (Math.abs(goal - cur) < 1e-4) cur = goal;
  const k = Math.min(N_STAGES - 1, Math.floor(cur)), k2 = Math.min(N_STAGES - 1, k + 1);
  const local = cur - k, blend = local < 0.3 ? 0 : smooth(Math.min(1, (local - 0.3) / 0.7));
  const active = blend > 0.5 ? k2 : k;
  if (active !== shown) { shown = active; box.classList.toggle('at-intro', active === 0); caps.forEach((c, i) => c.classList.toggle('on', i === active)); dots.forEach((d, i) => d.classList.toggle('on', i === active - 1)); }
  ctx.clearRect(0, 0, W, H);
  const wide = (WIDE = W >= 760), S = wide ? Math.min(W * 0.2, H * 0.38) : Math.min(W * 0.4, H * 0.24);
  const cx = wide ? W * 0.71 : W * 0.5, cy = wide ? H * 0.5 : H * 0.32;
  const X = x => cx + x * S, Y = y => cy + y * S;
  const A = STAGES[k], B = STAGES[k2], buckets = new Map();
  for (const p of P) {
    const a = A(p, t); let x = a[0], y = a[1], col = a[2], al = a[3], sz = a[4];
    const w = smooth(Math.min(1, Math.max(0, blend * 1.4 - p.c * 0.4)));   // staggered: each particle leaves a little later
    if (w > 0) { const b = B(p, t); x += (b[0] - x) * w; y += (b[1] - y) * w; al += (b[3] - al) * w; sz += (b[4] - sz) * w; if (w > 0.5) col = b[2]; }
    const key = col + '|' + Math.max(0, Math.min(8, Math.round(al * 8)));
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(X(x), Y(y), p.rot + (RM ? 0 : t * 0.15), sz * p.sz);
  }
  ctx.lineWidth = 0.9;
  for (const [key, arr] of buckets) {
    const [col, ai] = key.split('|'); if (ai === '0') continue;
    ctx.globalAlpha = ai / 8; ctx.strokeStyle = col; ctx.beginPath();
    for (let i = 0; i < arr.length; i += 4) {
      const x = arr[i], y = arr[i + 1], r = arr[i + 2], s = 3.2 * arr[i + 3];
      ctx.moveTo(x + Math.cos(r) * s, y + Math.sin(r) * s);
      ctx.lineTo(x + Math.cos(r + 2.094) * s, y + Math.sin(r + 2.094) * s);
      ctx.lineTo(x + Math.cos(r + 4.189) * s, y + Math.sin(r + 4.189) * s);
      ctx.closePath();
    }
    ctx.stroke();
  }
  const la = blend < 0.3 ? 1 - blend / 0.3 : 0;      // labels belong to the stage being held
  if (la > 0) { ctx.globalAlpha = la; labels(k, ctx, X, Y, S); }
  ctx.globalAlpha = 1;
}

size(); addEventListener('resize', () => { size(); frame(0); });
if (RM) { frame(0); addEventListener('scroll', () => frame(0), { passive: true }); return; }
cur = target();
let on = true;
new IntersectionObserver(([e]) => { on = e.isIntersecting; }).observe(box);
(function loop(now) { if (on) frame(now / 1000); requestAnimationFrame(loop); })(0);
frame(0);
})();
