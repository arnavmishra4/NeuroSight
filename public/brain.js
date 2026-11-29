// Hero: a brain drawn as a constellation of small outlined triangles. It turns slowly and pulls away
// from the cursor. On the overview, scrolling turns it towards one marked region (the example case's
// enhancing tumour) and dims the rest. Canvas 2D, no libraries. Reduced motion gets one still frame.
(() => {
const cv = document.getElementById('fil'), hero = document.getElementById('hero');
if (!cv || !hero) return;
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const FOCUS = hero.dataset.focus === 'tumour';
const PAL = ['#8052ff', '#8052ff', '#a58bff', '#ffb829', '#2fbf9f', '#e05cff', '#5b7cff'];
const TUMOUR = '#ffb829';
const T = [0.42, 0.22, 0.30];                       // tumour centre, model space (right hemisphere)
let seed = 11; const R = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

// Points on a brain-like surface: two hemispheres with a fissure, folds, cerebellum and brainstem.
function brain(n) {
  const pts = [];
  while (pts.length < n) {
    const u = R() * 2 - 1, th = R() * Math.PI * 2, s = Math.sqrt(1 - u * u);
    let x = s * Math.cos(th), y = u, z = s * Math.sin(th);
    const roll = R();
    if (roll < 0.84) {                               // cerebrum hemisphere
      const side = x >= 0 ? 1 : -1;
      const fold = 1 + 0.05 * Math.sin(9 * y + 4 * z) * Math.sin(7 * z - 3 * x);
      x = side * (0.06 + Math.abs(x) * 0.44) * fold; y = y * 0.6 * fold + 0.1; z = z * 1.0 * fold;
      if (y < 0.1) y = 0.1 + (y - 0.1) * 0.7;         // flatter underside
      if (y < -0.12 && z < -0.25) continue;            // room for the cerebellum
      if (y < -0.05 && z > 0.05 && z < 0.55) y -= 0.08 * Math.abs(x) / 0.5; // temporal lobe dips lower
    } else if (roll < 0.96) {                        // cerebellum, low at the back
      x *= 0.4; y = y * 0.18 - 0.36; z = z * 0.26 - 0.62;
    } else {                                         // brainstem
      x *= 0.1; y = y * 0.3 - 0.6; z = z * 0.1 - 0.32;
    }
    x += (R() - 0.5) * 0.03; y += (R() - 0.5) * 0.03; z += (R() - 0.5) * 0.03;
    const d = Math.hypot(x - T[0], y - T[1], z - T[2]);
    pts.push({ x, y, z, c: PAL[(R() * PAL.length) | 0], rot: R() * 6.28, sz: 0.6 + R() * 0.8, t: d < 0.17, ox: 0, oy: 0 });
  }
  for (let i = 0; i < 160; i++) {                    // the marked tumour: a dense cluster inside the surface
    const u = R() * 2 - 1, th = R() * 6.28, s = Math.sqrt(1 - u * u), rr = 0.11 * Math.cbrt(R());
    pts.push({ x: T[0] - 0.05 + rr * s * Math.cos(th), y: T[1] + rr * u, z: T[2] + rr * s * Math.sin(th), c: TUMOUR, rot: R() * 6.28, sz: 0.4 + R() * 0.5, t: true, ox: 0, oy: 0 });
  }
  return pts;
}

let P = [], W = 0, H = 0, ctx, dpr = 1;
function size() {
  dpr = Math.min(devicePixelRatio || 1, 2);
  const r = cv.getBoundingClientRect(); W = r.width; H = r.height;
  cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  ctx = cv.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  if (!P.length || P.small !== (W < 700)) { seed = 11; P = brain(W < 700 ? 900 : 1900); P.small = W < 700; }
}
size(); addEventListener('resize', () => { size(); if (RM) frame(0); });

const mouse = { x: -1e4, y: -1e4 };
addEventListener('pointermove', e => { const r = cv.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; }, { passive: true });

function progress() {                               // 0 at the top of the hero, 1 once it has scrolled away
  if (!FOCUS) return 0;
  const r = hero.getBoundingClientRect(), run = r.height - innerHeight; // the canvas is pinned for this distance
  return run > 0 ? Math.min(1, Math.max(0, -r.top / (run * 0.85))) : 0;
}
const ease = p => p * p * (3 - 2 * p);

function frame(t) {
  ctx.clearRect(0, 0, W, H);
  const p = ease(progress()), wide = W >= 900;
  const cx = wide ? W * (0.74 - 0.08 * p) : W * 0.5, cy = H * (wide ? 0.5 : 0.36);
  const scale = Math.min(W * (wide ? 0.27 : 0.5), H * 0.45) * (1 + 0.35 * p);
  // spin slowly; as p rises, settle facing the tumour side
  // sway around a side view (a brain reads best from the side); +x (right hemisphere) faces us at -pi/2
  const spin = -1.25 + (RM ? 0 : 0.5 * Math.sin(t * 0.18)), face = -1.2;
  const ay = spin + (face - spin) * p, ax = 0.22 - 0.1 * p;
  const sy = Math.sin(ay), cyw = Math.cos(ay), sx = Math.sin(ax), cxw = Math.cos(ax);
  const buckets = new Map();
  let tx = 0, ty = 0, tn = 0;
  for (const q of P) {
    let x = q.x * cyw + q.z * sy, z = -q.x * sy + q.z * cyw, y = q.y;
    const y2 = y * cxw - z * sx; z = y * sx + z * cxw; y = y2;
    const persp = 2.6 / (2.6 - z);
    let px = cx + x * scale * persp, py = cy - y * scale * persp;
    // pull away from the cursor, then ease back
    const dx = px - mouse.x, dy = py - mouse.y, d2 = dx * dx + dy * dy;
    if (!RM && d2 < 9000) { const k = (1 - d2 / 9000) * 18 / Math.sqrt(d2 + 1); q.ox += dx * k * 0.08; q.oy += dy * k * 0.08; }
    q.ox *= 0.9; q.oy *= 0.9; px += q.ox; py += q.oy;
    const depth = (z + 1) / 2;                      // 0 back .. 1 front
    let a = (0.18 + 0.62 * depth) * (wide ? 1 : 0.55), col = q.c;
    if (q.t) { col = TUMOUR; a = Math.min(1, a + p * 0.6); tx += px; ty += py; tn++; }
    else a *= 1 - 0.55 * p;
    const key = col + '|' + Math.round(a * 8);
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(px, py, q.rot + (RM ? 0 : t * 0.3), q.sz * persp * (q.t ? 1 + p : 1));
  }
  ctx.lineWidth = 0.9;
  for (const [key, arr] of buckets) {
    const [col, ai] = key.split('|');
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
  ctx.globalAlpha = 1;
  // label the marked region once the scroll has turned the brain towards it
  if (FOCUS && tn && p > 0.35) {
    const a = Math.min(1, (p - 0.35) / 0.4), lx = tx / tn, ly = ty / tn;
    const ex = lx + (wide ? 70 : 40), ey = ly - (wide ? 70 : 50);
    ctx.globalAlpha = a; ctx.strokeStyle = TUMOUR; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(lx, ly, 26 + 6 * Math.sin(t * 2), 0, 7); ctx.moveTo(lx + 18, ly - 18); ctx.lineTo(ex, ey); ctx.lineTo(ex + 34, ey); ctx.stroke();
    ctx.fillStyle = '#fff'; ctx.font = '600 11px "Inter Tight",system-ui,sans-serif';
    ctx.fillText('ENHANCING TUMOUR · 12.4 CC', ex + 40, ey + 4);
    ctx.fillStyle = '#9a9a9a'; ctx.font = '400 11px "Inter Tight",system-ui,sans-serif';
    ctx.fillText('example case NS-00421, synthetic', ex + 40, ey + 20);
    ctx.globalAlpha = 1;
  }
}

if (RM) { frame(0); return; }
let on = true;
new IntersectionObserver(([e]) => { on = e.isIntersecting; }, { rootMargin: '80px' }).observe(cv);
(function loop(now) { if (on) frame(now / 1000); requestAnimationFrame(loop); })(0);
})();
