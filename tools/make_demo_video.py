#!/usr/bin/env python3
"""
Record the narrated demo video for this case.

For maintainers only. Learners never need this, or anything it installs.

Needs Python 3.10+, ffmpeg on your PATH, and:
    pip install playwright kokoro-onnx soundfile numpy
    python -m playwright install chromium
plus the Kokoro voice files kokoro-v1.0.onnx and voices-v1.0.bin from
https://github.com/thewh1teagle/kokoro-onnx/releases (Apache-2.0).

    python tools/make_demo_video.py --model kokoro-v1.0.onnx --voices voices-v1.0.bin
    python tools/make_demo_video.py --model ... --voices ... --preview 5,20,45,70

What it does: speaks each line of tools/narration.json, sizes every scene to
its narration, films the repo's real outputs (the chart, the terminal, the
click-through page) frame by frame in a headless browser, burns in captions,
and writes media/case01-demo.mp4: 1920x1080, 30 fps, H.264 + AAC.
--preview only saves stills at the given seconds, to check the layout first.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import story  # noqa: E402
import timeline_chart  # noqa: E402
from timeline import DEFAULT_BUNDLE  # noqa: E402

FPS, W, H, DPR = 30, 1280, 720, 1.5      # CSS pixels x DPR = 1920x1080 frames, drawn at full size
LEAD, GAP, TAIL = 0.6, 0.35, 0.9          # seconds of air around narration in each scene
NARRATION = ROOT / "tools" / "narration.json"
OUT = ROOT / "media" / "case01-demo.mp4"
FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"

CAPTION_CSS = (
    "#cap{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);max-width:1120px;"
    "width:max-content;background:rgba(10,14,20,.86);color:#fff;font:600 21px/1.35 " + FONT + ";"
    "padding:10px 20px;border-radius:10px;text-align:center;z-index:99}#cap:empty{display:none}")

SET_TIME = "ms => document.getAnimations().forEach(a => { a.pause(); a.currentTime = ms; })"


# ---------------------------------------------------------------- narration

def synthesize(cfg, model, voices, work):
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(model, voices)
    sr = 24000
    for i, scene in enumerate(cfg["scenes"]):
        for j, line in enumerate(scene["lines"]):
            samples, sr = k.create(line["say"], voice=cfg["voice"], speed=cfg["speed"], lang="en-us")
            path = work / f"line_{i}_{j}.wav"
            sf.write(path, samples, sr)
            line["audio"], line["dur"] = str(path), len(samples) / sr
    return sr


def plan(cfg):
    """Each scene lasts as long as its narration needs, and at least its minimum."""
    for scene in cfg["scenes"]:
        t = LEAD
        for line in scene["lines"]:
            line["start"], line["end"] = t, t + line["dur"]
            t = line["end"] + GAP
        scene["frames"] = round(max(scene["min"], t - GAP + TAIL) * FPS)
        scene["dur"] = scene["frames"] / FPS


def build_audio(cfg, sr, path):
    import numpy as np
    import soundfile as sf
    total = sum(s["frames"] for s in cfg["scenes"]) / FPS
    track = np.zeros(int(round(total * sr)) + sr, dtype=np.float32)
    offset = 0.0
    for scene in cfg["scenes"]:
        for line in scene["lines"]:
            clip, _ = sf.read(line["audio"], dtype="float32")
            i = int(round((offset + line["start"]) * sr))
            track[i:i + len(clip)] += clip
        offset += scene["dur"]
    track = track[:int(round(total * sr))]
    peak = float(np.abs(track).max())
    if peak > 0.98:
        track *= 0.98 / peak
    sf.write(path, track, sr)


def caption_at(scene, t):
    for line in scene["lines"]:
        if line["start"] - 0.1 <= t <= line["end"] + 0.35:
            return line.get("show", line["say"])
    return ""


# ---------------------------------------------------------------- pages

def card_html(lines, bg, fg, sub):
    rows = "".join(f'<div class="f d{i}" style="{style}">{text}</div>'
                   for i, (text, style) in enumerate(lines))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:{bg};color:{fg};font-family:{FONT};
display:flex;align-items:center}}
.w{{padding:0 96px 60px}}
.f{{opacity:0;animation:in .8s ease-out forwards}}
{''.join(f'.d{i}{{animation-delay:{0.1 + 0.5 * i:.1f}s}}' for i in range(len(lines)))}
@keyframes in{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
.sub{{color:{sub}}}
</style></head><body><div class="w">{rows}</div></body></html>"""


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def title_page(cfg):
    c = cfg["title_card"]
    return card_html([
        (esc(c["series"]), "font-size:22px;font-weight:600;color:#a9c4ea"),
        (esc(c["title"]), "font-size:64px;line-height:1.05;font-weight:700;margin:.15em 0 .3em;max-width:1000px"),
        (esc(c["tagline"]), "font-size:26px;color:#d4e3f8;max-width:1000px"),
        (esc(c["note"]), "font-size:18px;color:#a9c4ea;margin-top:28px"),
    ], "#0e3d7e", "#ffffff", "#a9c4ea")


def end_page(cfg):
    c = cfg["end_card"]
    return card_html([
        (esc(c["heading"]), "font-size:64px;line-height:1.05;font-weight:700"),
        (esc(c["clone"]), "font:500 24px/1.4 'DejaVu Sans Mono',Menlo,Consolas,monospace;margin:22px 0;"
                          "background:#0a2a57;padding:12px 18px;border-radius:10px;display:inline-block"),
        (esc(c["next"]), "font-size:28px;color:#d4e3f8"),
        (esc(c["by"]), "font-size:20px;color:#a9c4ea;margin-top:26px"),
        (esc(c["small"]), "font-size:16px;color:#a9c4ea;margin-top:6px"),
    ], "#0e3d7e", "#ffffff", "#a9c4ea")


def chart_page(svg):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:#e9eef5;display:flex;justify-content:center}}
.c{{width:975px;margin-top:10px}} .c svg{{width:100%;height:auto;display:block}}
</style></head><body><div class="c">{svg}</div></body></html>"""


TERMINAL_PAGE = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:#0f141b;color:#d7dde6}}
.bar{{height:34px;background:#1b222c;display:flex;align-items:center;gap:8px;padding:0 14px;
font:13px {FONT};color:#8b95a3}}
.dot{{width:12px;height:12px;border-radius:50%;background:#3a434f}}
pre{{margin:0;padding:18px 22px;font:13.5px/1.45 'DejaVu Sans Mono',Menlo,Consolas,monospace;white-space:pre}}
.p{{color:#7ee2a8}} .cur{{background:#d7dde6;color:#0f141b}}
</style></head><body><div class="bar"><span class="dot"></span><span class="dot"></span>
<span class="dot"></span><span style="margin-left:10px">{ROOT.name}</span></div>
<pre id="t"></pre></body></html>"""

SET_TERMINAL = """([prompt, typed, out, cursor]) => {
  const t = document.getElementById('t'); t.replaceChildren();
  const p = document.createElement('span'); p.className = 'p'; p.textContent = prompt; t.append(p);
  t.append(document.createTextNode(typed));
  if (cursor) { const c = document.createElement('span'); c.className = 'cur'; c.textContent = ' '; t.append(c); }
  if (out) t.append(document.createTextNode('\\n' + out));
}"""


# ---------------------------------------------------------------- filming

def add_caption(page):
    page.add_style_tag(content=CAPTION_CSS)
    page.evaluate("() => { const d = document.createElement('div'); d.id = 'cap'; document.body.append(d); }")


def film(page, scene, frames_dir, draw, still_key=None, only=None):
    """Shoot every frame of a scene. Frames that can't have changed are hard-linked, not re-shot."""
    frames_dir.mkdir(parents=True, exist_ok=True)
    prev_key = prev_path = None
    for f in range(scene["frames"]):
        t = f / FPS
        cap = caption_at(scene, t)
        draw(page, t)  # always runs, so clicks happen on time even in preview mode
        if only is not None and f not in only:
            continue
        path = frames_dir / f"{f:05d}.jpg"
        key = (still_key(t), cap) if still_key else None
        if key is not None and key == prev_key and only is None:
            path.unlink(missing_ok=True)
            os.link(prev_path, path)
            continue
        page.evaluate("c => { document.getElementById('cap').textContent = c; }", cap)
        page.screenshot(path=str(path), type="jpeg", quality=92)
        prev_key, prev_path = key, path


def card_scene(html):
    def setup(page):
        page.set_content(html)
        add_caption(page)

    def draw(page, t):
        page.evaluate(SET_TIME, t * 1000)

    return setup, draw, (lambda t: round(min(t, 3.2) * FPS))  # fade-ins are over by 3.2s


def chart_scene(bundle, scene):
    svg = timeline_chart.render(bundle)
    steps = len(story.steps(bundle))
    finish = (steps * timeline_chart.STEP + 2.0) * 1000  # every step shown, bars grown

    def setup(page):
        page.set_content(chart_page(svg))
        add_caption(page)

    def draw(page, t):
        page.evaluate(SET_TIME, finish * t / scene["dur"])

    return setup, draw, None


def terminal_scene(scene):
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "timeline.py")],
                         capture_output=True, text=True, check=True).stdout.strip("\n")
    lines = out.split("\n")
    prompt, cmd = f"~/{ROOT.name} $ ", "python scripts/timeline.py"
    type_start, per_char, per_line = 0.5, 0.045, 0.09
    out_start = type_start + len(cmd) * per_char + 0.4

    def state(t):
        typed = cmd[:max(0, min(len(cmd), int((t - type_start) / per_char)))]
        shown = max(0, min(len(lines), int((t - out_start) / per_line))) if t >= out_start else 0
        done = shown == len(lines)
        cursor = (int(t * 2) % 2 == 0) if (t < type_start or done) else True
        return typed, shown, cursor

    def setup(page):
        page.set_content(TERMINAL_PAGE)
        add_caption(page)

    def draw(page, t):
        typed, shown, cursor = state(t)
        body = "\n".join(lines[:shown])
        if shown == len(lines):
            body += "\n\n" + prompt
        page.evaluate(SET_TERMINAL, [prompt, typed, body, cursor and shown < len(lines)])

    return setup, draw, state


def story_scenes(bundle, story_scene, measures_scene):
    """The click-through page, filmed as two scenes on one browser page."""
    n = len(story.steps(bundle))
    clock = {"last": 0.0}

    def act(page, t, js):
        page.evaluate(js)
        clock["last"] = t

    def setup(page):
        page.add_init_script(
            "const mm = window.matchMedia.bind(window);"
            "window.matchMedia = q => q.includes('reduced-motion') ? {matches: true} : mm(q);")
        page.goto((ROOT / "output" / "visit_story.html").as_uri())
        page.wait_for_timeout(600)
        page.add_style_tag(content=f"details pre{{max-height:190px}}body{{padding-bottom:380px}}main{{min-height:{H}px}}")
        # keeps the next section off screen under the captions, and leaves room to scroll the bars to the top
        add_caption(page)
        page.evaluate("() => document.querySelector('main').scrollIntoView()")

    plan1 = [(0.16, "document.getElementById('next').click()"),
             (0.32, "document.getElementById('next').click()"),
             (0.48, "document.getElementById('next').click()"),
             (0.62, "document.getElementById('next').click()"),
             (0.76, "document.getElementById('rawbox').open = true")]
    done1 = set()

    def draw1(page, t):
        for i, (frac, js) in enumerate(plan1):
            if i not in done1 and t >= frac * story_scene["dur"]:
                act(page, t, js)
                done1.add(i)
        page.evaluate(SET_TIME, (t - clock["last"]) * 1000)

    # Measures scene: jump to the step where each bar becomes possible, one after another.
    pip = "i => document.querySelectorAll('#pips button')[i].click()"
    story_last = sum(1 for _, js in plan1 if "next" in js)  # step reached at the end of scene 1
    reveal = [k for k in sorted(set(_measure_steps(bundle)) | {n}) if k > story_last]
    plan2 = [(0.16 * i, k) for i, k in enumerate(reveal)]
    done2 = set()

    def draw2(page, t):
        if not done2 and t == 0:
            page.evaluate("() => { document.getElementById('rawbox').open = false;"
                          "document.querySelector('.measures').scrollIntoView(); }")
        for i, (frac, idx) in enumerate(plan2):
            if i not in done2 and t >= frac * measures_scene["dur"]:
                page.evaluate(pip, idx)
                clock["last"] = t
                done2.add(i)
        page.evaluate(SET_TIME, (t - clock["last"]) * 1000)

    return setup, draw1, draw2


def _measure_steps(bundle):
    """The step index at which each measurement becomes possible (same rule as the page)."""
    steps = story.steps(bundle)
    first = {}
    for k, s in enumerate(steps):
        for t in s["times"]:
            first.setdefault(t, k)
    return [max(first.get(m["start"], 0), first.get(m["end"], 0)) for m in story.measures(bundle)]


def encode(frames_dir, out):
    tmp = out.with_name(out.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                    "-i", str(frames_dir / "%05d.jpg"), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "18", "-tune", "animation", "-pix_fmt", "yuv420p",
                    "-profile:v", "high", "-r", str(FPS), str(tmp)], check=True)
    tmp.rename(out)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--voices", required=True)
    ap.add_argument("--chrome", help="path to a Chrome/Chromium binary (default: Playwright's)")
    ap.add_argument("--preview", help="comma-separated seconds: save stills only, no video")
    ap.add_argument("--work", help="keep working files here (default: a temp folder)")
    ap.add_argument("--scenes", help="re-film only these scenes (comma-separated ids) and reuse the "
                                     "other scenes' finished files from --work")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    cfg = json.loads(NARRATION.read_text(encoding="utf-8"))
    bundle = json.loads(Path(DEFAULT_BUNDLE).read_text(encoding="utf-8"))
    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="demo_"))
    work.mkdir(parents=True, exist_ok=True)

    sr = synthesize(cfg, args.model, args.voices, work)
    plan(cfg)
    total = sum(s["dur"] for s in cfg["scenes"])
    print("scenes:", ", ".join(f'{s["id"]} {s["dur"]:.1f}s' for s in cfg["scenes"]), f"| total {total:.1f}s")

    scenes = {s["id"]: s for s in cfg["scenes"]}
    starts, acc = {}, 0.0
    for s in cfg["scenes"]:
        starts[s["id"]], acc = acc, acc + s["dur"]

    only = {}
    if args.preview:
        for sec in (float(x) for x in args.preview.split(",")):
            for s in cfg["scenes"]:
                if starts[s["id"]] <= sec < starts[s["id"]] + s["dur"]:
                    only.setdefault(s["id"], set()).add(int((sec - starts[s["id"]]) * FPS))

    redo = set(args.scenes.split(",")) if args.scenes else None

    def want(sid):
        if args.preview:
            return sid in only
        return redo is None or sid in redo or not (work / f"scene_{sid}.mp4").exists()

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chrome) if args.chrome else p.chromium.launch()
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=DPR)
        sel = (lambda sid: only.get(sid, set())) if args.preview else (lambda sid: None)

        for sid, (setup, draw, key) in (("title", card_scene(title_page(cfg))),
                                         ("chart", chart_scene(bundle, scenes["chart"])),
                                         ("terminal", terminal_scene(scenes["terminal"])),
                                         ("end", card_scene(end_page(cfg)))):
            if not want(sid):
                continue
            page = ctx.new_page()
            setup(page)
            film(page, scenes[sid], work / sid, draw, key, sel(sid))
            page.close()

        if want("story") or want("measures"):
            setup, draw1, draw2 = story_scenes(bundle, scenes["story"], scenes["measures"])
            page = ctx.new_page()
            setup(page)
            film(page, scenes["story"], work / "story", draw1, None, sel("story") if want("story") else set())
            film(page, scenes["measures"], work / "measures", draw2, None, sel("measures") if want("measures") else set())
            page.close()
        browser.close()

    if args.preview:
        for sid, frames in only.items():
            for f in sorted(frames):
                src = work / sid / f"{f:05d}.jpg"
                dst = work / f"preview_{starts[sid] + f / FPS:05.1f}s_{sid}.jpg"
                shutil.copy(src, dst)
                print("preview:", dst)
        return

    parts = []
    for s in cfg["scenes"]:
        out = work / f'scene_{s["id"]}.mp4'
        if want(s["id"]):
            encode(work / s["id"], out)
        parts.append(out)
    (work / "list.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    video = work / "video.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(work / "list.txt"), "-c", "copy", str(video)], check=True)
    audio = work / "narration.wav"
    build_audio(cfg, sr, audio)
    OUT.parent.mkdir(exist_ok=True)
    tmp = OUT.with_name(OUT.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(audio),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.rename(OUT)
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB, {total:.1f}s)")


if __name__ == "__main__":
    main()
