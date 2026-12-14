"""
Build a click-through page that tells Rosa's visit step by step.

Press play (or use the arrow keys). Each step shows, in plain English, what
happened, who did it, which computer recorded it, where it lives in the data,
and why it matters. The swimlane fills in as you go, and the measurement bars
grow once the visit reaches them. "See the real data" shows the raw FHIR.

Writes output/visit_story.html: one self-contained page you can open in any
browser. Standard library only.

    python scripts/visit_story.py                          # -> output/visit_story.html
    python scripts/visit_story.py my_bundle.json out.html  # your own synthetic bundle
"""

import json
import sys
from datetime import timedelta
from pathlib import Path

import story
from timeline import DEFAULT_BUNDLE, ROOT, minutes

DEFAULT_OUT = ROOT / "output" / "visit_story.html"


def page_data(bundle):
    steps = story.steps(bundle)
    measures = story.measures(bundle)
    times = [t for s in steps for t in s["times"]]
    first, last = min(times), max(times)
    start = first.replace(minute=0 if first.minute < 30 else 30, second=0)
    end = last.replace(minute=30 if last.minute < 30 else 0, second=0) + (
        timedelta(hours=1) if last.minute >= 30 else timedelta(0))
    total = minutes(start, end)

    step_of = {}
    for k, s in enumerate(steps):
        for t in s["times"]:
            step_of.setdefault(t, k)

    return {
        "lanes": story.LANES,
        "resources": len(bundle.get("entry", [])),
        "axis": {"total": total, "ticks": [
            {"min": m, "label": f"{start + timedelta(minutes=m):%H:%M}"}
            for m in range(0, total + 1, 30)]},
        "steps": [{
            "lane": s["lane"], "who": s["who"], "system": s["system"],
            "time": f"{s['times'][0]:%H:%M}",
            "mins": sorted({minutes(start, t) for t in s["times"]}),
            "short": s["short"], "text": s["text"], "field": s["field"],
            "why": s["why"], "raw": s["raw"],
        } for s in steps],
        "measures": [{
            "name": m["name"], "jargon": m["jargon"], "value": m["value"],
            "start": minutes(start, m["start"]), "end": minutes(start, m["end"]),
            "step": max(step_of.get(m["start"], 0), step_of.get(m["end"], 0)),
        } for m in measures],
    }


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chest pain at 9:04 PM</title>
<meta name="claude:search" content="Case 01 of Health Systems 101: an animated, click-through story of one made-up emergency room visit, drawn as a swimlane timeline with one row per hospital team. Play it or step through it: each step explains in plain English what happened, who did it, which computer recorded it and the raw FHIR data behind it, while bars for hospital metrics like length of stay fill in. A healthcare IT explainer for people with no medical background.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#10141b);--ink:light-dark(#14171c,#eef1f5);--ink2:light-dark(#5b6370,#a3abb8);--line:light-dark(#e2e6ed,#2b323d);--band:light-dark(#0e3d7e,#0a2342);--ev:light-dark(#257de0,#338ced);--ms:light-dark(#f47230,#e76624);--soft:light-dark(#eef5fd,#15233a);--card:light-dark(#ffffff,#161c26)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;overflow-x:clip}
.band{padding-block:clamp(22px,3.5vw,48px);padding-left:max(4vw,16px,env(safe-area-inset-left,0px));padding-right:max(4vw,16px,env(safe-area-inset-right,0px))}
.wrap{max-width:1240px;margin:0 auto}
h1,h2{line-height:1.05;margin:0}
pre{overflow-x:auto}code{overflow-wrap:anywhere}button{font:inherit}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
</style>
</head>
<body>

<style>
.hero{background:var(--band);color:#fff}
.hero h1{font-size:clamp(32px,5vw,48px);font-weight:700}
.hero .series{margin:0 0 .5em;color:#a9c4ea;font-size:15px;font-weight:600}
.hero p{max-width:68ch;margin:.7em 0 0;color:#d4e3f8;font-size:17px}
.hero small{display:block;margin-top:.8em;color:#a9c4ea;font-size:14px}
</style>
<header class="band hero"><div class="wrap">
<p class="series">Health Systems 101 · Case 01</p>
<h1>Chest pain at 9:04 PM</h1>
<p>Follow Rosa's emergency room visit through every team, and every computer, that touches it. Press play, or use the arrow keys. No medical background needed.</p>
<small>Rosa, her hospital and her test results are made up. The way the visit gets recorded is real.</small>
</div></header>

<style>
.stage{display:grid;gap:24px;grid-template-columns:minmax(0,1fr);align-items:start}
@media(min-width:980px){.stage{grid-template-columns:minmax(0,1fr) 390px}}
#lanes{width:100%;display:block;overflow:visible}
.card{background:var(--soft);border-radius:14px;padding:20px 22px;display:flex;flex-direction:column;gap:12px}
.top{display:flex;align-items:baseline;justify-content:space-between;gap:12px}
.clock{font-size:42px;font-weight:700;line-height:1;font-variant-numeric:tabular-nums}
.count{color:var(--ink2);font-size:14px}
.what{font-size:20px;line-height:1.4;margin:0;font-weight:600}
.facts{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 14px;margin:0;font-size:15px}
.facts dt{color:var(--ink2)}.facts dd{margin:0}
.why{margin:0;font-size:15px}.why b{color:var(--ink)}
details summary{cursor:pointer;color:var(--ev);font-weight:600;font-size:15px;min-height:28px}
details pre{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px;font-size:13px;max-height:280px;overflow:auto;margin:8px 0 0}
.ctrl{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:18px}
.ctrl>button{min-height:44px;padding:0 18px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--ink);font-weight:600;cursor:pointer}
.ctrl>button.main{background:var(--ev);border-color:var(--ev);color:#fff;min-width:112px}
button:focus-visible{outline:3px solid var(--ms);outline-offset:2px}
.pips{display:flex;flex-wrap:wrap;gap:2px}
.pips button{width:28px;height:28px;padding:0;border:0;background:none;cursor:pointer;display:grid;place-items:center}
.pips button::after{content:"";width:12px;height:12px;border-radius:50%;border:2px solid var(--ev);background:transparent}
.pips button.done::after{background:var(--ev);opacity:.5}
.pips button[aria-current=step]::after{background:var(--ev);opacity:1;transform:scale(1.25)}
.pulse{animation:pulse 1.6s ease-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes pulse{0%{opacity:.7;transform:scale(1)}100%{opacity:0;transform:scale(3.2)}}
.now{transition:transform .5s ease}
</style>
<main class="band"><div class="wrap">
<div class="stage">
  <div>
    <svg id="lanes" role="img" aria-label="Swimlane timeline: one row per hospital team, dots for events"></svg>
    <div class="ctrl">
      <button id="back" type="button" aria-label="Previous step">Back</button>
      <button id="play" class="main" type="button">Play</button>
      <button id="next" type="button" aria-label="Next step">Next</button>
      <div class="pips" id="pips" aria-label="Jump to a step"></div>
    </div>
  </div>
  <article class="card" aria-live="polite">
    <div class="top"><div class="clock" id="clock"></div><div class="count" id="count"></div></div>
    <p class="what" id="what"></p>
    <dl class="facts">
      <dt>Who</dt><dd id="who"></dd>
      <dt>Recorded in</dt><dd id="sys"></dd>
      <dt>In the data</dt><dd><code id="field"></code></dd>
    </dl>
    <p class="why"><b>Why it matters:</b> <span id="why"></span></p>
    <details id="rawbox"><summary>See the real data for this step</summary><pre id="raw"></pre></details>
  </article>
</div>
</div></main>

<style>
.measures{border-top:1px solid var(--line)}
.measures h2{font-size:clamp(26px,3.4vw,36px)}
.measures>div>p{color:var(--ink2);max-width:70ch;margin:.5em 0 1.2em}
.row{display:grid;grid-template-columns:minmax(0,230px) minmax(0,1fr) 84px;gap:16px;align-items:center;padding:12px 0;border-top:1px solid var(--line);transition:opacity .4s}
.row.wait{opacity:.4}
.nm{font-weight:600}.nm span{display:block;font-weight:400;font-size:13px;color:var(--ink2)}
.track{position:relative;height:14px;border-radius:7px;background:var(--line)}
.fill{position:absolute;top:0;bottom:0;border-radius:7px;background:var(--ms);transition:width .9s ease-out}
.val{font-weight:700;font-size:20px;font-variant-numeric:tabular-nums;text-align:right}
@media(max-width:600px){.row{grid-template-columns:minmax(0,1fr) 70px}.track{grid-column:1/-1;grid-row:2}}
.foot{color:var(--ink2);font-size:14px}
</style>
<section class="band measures"><div class="wrap">
<h2>What the hospital measures</h2>
<p>Every number here is two timestamps subtracted, and the two usually come from different teams' computers. Each bar fills in once the visit reaches it.</p>
<div id="rows"></div>
<p class="foot">Synthetic data. Built by scripts/visit_story.py from data/visit_bundle.json. Health Systems 101, Case 01.</p>
</div></section>

<script type="application/json" id="data">__DATA__</script>
<script>
{
const D = JSON.parse(document.getElementById('data').textContent);
const S = D.steps, L = D.lanes, M = D.measures, A = D.axis, N = S.length;
const $ = id => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';
const svg = $('lanes');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
let k = 0, timer = null;

const el = (tag, attrs, text) => {
  const e = document.createElementNS(NS, tag);
  for (const a in attrs) e.setAttribute(a, attrs[a]);
  if (text != null) e.textContent = text;
  return e;
};

function draw() {
  const w = svg.clientWidth || 800, narrow = w < 640;
  const left = narrow ? 96 : 176, right = 12, top = 30, lh = narrow ? 54 : 62;
  const h = top + lh * L.length + 6;
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.setAttribute('height', h);
  svg.replaceChildren();
  const x = m => left + (w - left - right) * m / A.total;
  const laneY = id => top + L.findIndex(l => l.id === id) * lh + lh / 2;

  A.ticks.forEach(t => {
    if (narrow && t.min % 60) return;
    svg.append(el('line', {x1: x(t.min), x2: x(t.min), y1: top - 6, y2: h - 6, stroke: 'var(--line)'}));
    svg.append(el('text', {x: x(t.min), y: top - 12, 'text-anchor': 'middle', 'font-size': 12, fill: 'var(--ink2)'}, t.label));
  });
  L.forEach((ln, i) => {
    const y0 = top + i * lh;
    svg.append(el('line', {x1: 0, x2: w - right, y1: y0 + lh, y2: y0 + lh, stroke: 'var(--line)'}));
    svg.append(el('text', {x: 0, y: y0 + lh / 2 - (narrow ? -4 : 2), 'font-size': narrow ? 12 : 14, 'font-weight': 600, fill: 'var(--ink)'}, ln.name));
    if (!narrow) svg.append(el('text', {x: 0, y: y0 + lh / 2 + 15, 'font-size': 12, fill: 'var(--ink2)'}, ln.system));
  });

  if (k < N) {
    const nx = x(S[k].mins[0]);
    svg.append(el('line', {x1: nx, x2: nx, y1: top - 4, y2: h - 6, stroke: 'var(--ink)', 'stroke-width': 1.5, 'stroke-dasharray': '4 3'}));
  }

  S.forEach((s, i) => {
    const y = laneY(s.lane), past = i <= k;
    s.mins.forEach(m => {
      if (i === k) svg.append(el('circle', {cx: x(m), cy: y, r: 6, fill: 'none', stroke: 'var(--ev)', 'stroke-width': 2, class: 'pulse'}));
      svg.append(el('circle', {cx: x(m), cy: y, r: i === k ? 7 : 5.5, fill: past ? 'var(--ev)' : 'var(--bg)', stroke: past ? 'var(--bg)' : 'var(--line)', 'stroke-width': 2}));
    });
  });

  const ends = {};
  S.forEach((s, i) => {
    if (i > k || (narrow && i !== k)) return;
    const cx = x(s.mins[0]), cy = laneY(s.lane), wd = s.short.length * (i === k ? 7.2 : 6.6);
    let lx = cx + 10, anchor = 'start';
    if (lx + wd > w - right) { lx = cx - 10; anchor = 'end'; }
    const l0 = anchor === 'start' ? lx : lx - wd, r0 = anchor === 'start' ? lx + wd : lx;
    const key = r => s.lane + r;
    const row = (ends[key(0)] ?? -1) < l0 - 6 ? 0 : (ends[key(1)] ?? -1) < l0 - 6 ? 1 : 0;
    ends[key(row)] = r0;
    svg.append(el('text', {x: lx, y: row ? cy + 21 : cy - 11, 'text-anchor': anchor, 'font-size': 12,
      'font-weight': i === k ? 700 : 400, fill: 'var(--ink)'}, s.short));
  });
}

function card() {
  const end = k === N, s = S[Math.min(k, N - 1)];
  $('clock').textContent = end ? 'Done' : s.time;
  $('count').textContent = end ? `${N} steps, ${L.length} teams` : `Step ${k + 1} of ${N}`;
  $('what').textContent = end
    ? `That's the whole visit: ${N} things happened, recorded by ${L.length} teams in ${L.length} different computers.`
    : s.text;
  $('who').textContent = end ? 'Everyone, in turn' : s.who;
  $('sys').textContent = end ? `${L.length} systems, stitched together later` : s.system;
  $('field').textContent = end ? `One FHIR Bundle, ${D.resources} resources` : s.field;
  $('why').textContent = end
    ? 'Every number below is two of these timestamps subtracted. When a dashboard number looks wrong, it is usually because someone used the wrong clock.'
    : s.why;
  $('raw').textContent = end ? '' : s.raw;
  $('rawbox').hidden = end;
}

function bars() {
  $('rows').querySelectorAll('.row').forEach((r, i) => {
    const m = M[i], done = k >= m.step;
    r.classList.toggle('wait', !done);
    r.querySelector('.fill').style.width = done ? ((m.end - m.start) / A.total * 100) + '%' : '0%';
    r.querySelector('.val').textContent = done ? m.value : '...';
  });
}

function pips() {
  $('pips').querySelectorAll('button').forEach((b, i) => {
    b.classList.toggle('done', i < k);
    if (i === k) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
  });
}

function show(i) {
  k = Math.max(0, Math.min(N, i));
  draw(); card(); bars(); pips();
  $('back').disabled = k === 0;
  $('next').disabled = k === N;
  if (!timer) $('play').textContent = k === N ? 'Replay' : 'Play';
}

function stop() { clearInterval(timer); timer = null; $('play').textContent = k === N ? 'Replay' : 'Play'; }
function play() {
  if (k === N) show(0);
  $('play').textContent = 'Pause';
  timer = setInterval(() => { if (k >= N) stop(); else { show(k + 1); if (k === N) stop(); } }, 4500);
}

$('rows').innerHTML = M.map(() =>
  '<div class="row wait"><div class="nm"></div><div class="track"><div class="fill"></div></div><div class="val"></div></div>').join('');
$('rows').querySelectorAll('.row').forEach((r, i) => {
  const nm = r.querySelector('.nm'), sub = document.createElement('span');
  nm.textContent = M[i].name; sub.textContent = M[i].jargon; nm.append(sub);
  r.querySelector('.fill').style.left = (M[i].start / A.total * 100) + '%';
});
$('pips').innerHTML = S.map(() => '<button type="button"></button>').join('') + '<button type="button"></button>';
$('pips').querySelectorAll('button').forEach((b, i) => {
  b.setAttribute('aria-label', i < N ? `Step ${i + 1}: ${S[i].short}` : 'Summary');
  b.addEventListener('click', () => { stop(); show(i); });
});

$('back').addEventListener('click', () => { stop(); show(k - 1); });
$('next').addEventListener('click', () => { stop(); show(k + 1); });
$('play').addEventListener('click', () => timer ? stop() : play());
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight') { stop(); show(k + 1); }
  if (e.key === 'ArrowLeft') { stop(); show(k - 1); }
});
const ro = new ResizeObserver(draw);
ro.observe(svg);

show(0);
if (!reduce) setTimeout(() => { if (!timer && k === 0) play(); }, 1200);
}
</script>
</body>
</html>
"""


def render(bundle):
    data = json.dumps(page_data(bundle)).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", data)


def main(bundle_path=DEFAULT_BUNDLE, out_path=DEFAULT_OUT):
    bundle = json.loads(Path(bundle_path).read_text(encoding="utf-8"))
    Path(out_path).write_text(render(bundle), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(args[0] if args else DEFAULT_BUNDLE, args[1] if len(args) > 1 else DEFAULT_OUT)
