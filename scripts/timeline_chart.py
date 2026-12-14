"""
Draw Rosa's ER visit as an animated picture.

The visit plays step by step: a caption says what happened in plain English,
a dot pops up in the row of the team that did it, and a "now" line moves
along the clock. As each measurement becomes possible, its orange bar grows
at the bottom. Then it loops.

The animation is CSS inside the SVG, so it plays on GitHub with no scripts.
Viewers who ask their system for reduced motion, and any viewer that can't
animate, see the finished picture.

Writes output/visit_timeline.svg. Standard library only.

    python scripts/timeline_chart.py                         # -> output/visit_timeline.svg
    python scripts/timeline_chart.py my_bundle.json out.svg  # your own synthetic bundle
"""

import json
import sys
from datetime import timedelta
from pathlib import Path
from xml.sax.saxutils import escape

import story
from timeline import DEFAULT_BUNDLE, ROOT, minutes

DEFAULT_OUT = ROOT / "output" / "visit_timeline.svg"

# Colors from the dataviz reference palette (light). Blue = something happened. Orange = a measurement.
SURFACE, TEXT, TEXT_2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
EVENT, MEASURE, CONNECTOR, NOW, BAND = "#257de0", "#f47230", "#b3b3b3", "#191919", "#eef5fd"
FONT = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

# Timing (seconds): each step gets STEP, then the finished picture holds for HOLD.
STEP, HOLD = 1.8, 6.0
FADE, GLIDE = 0.8, 2.0  # percent of the loop

# Layout (px)
W, X0, X1 = 1200, 220, 1150
TOP, LANE_H = 162, 64
CHAR_W = 6.6  # rough width of one 12px character, for label collision checks


def render(bundle):
    steps = story.steps(bundle)
    measures = story.measures(bundle)
    n = len(steps)
    total_s = n * STEP + HOLD

    def pct(k):  # where step k starts, as a percent of the loop
        return k * STEP / total_s * 100

    # Time axis, rounded out to the half hour.
    times = [t for s in steps for t in s["times"]]
    start = min(times).replace(minute=0 if min(times).minute < 30 else 30, second=0)
    last = max(times)
    end = last.replace(minute=30 if last.minute < 30 else 0, second=0) + (
        timedelta(hours=1) if last.minute >= 30 else timedelta(0))
    span = minutes(start, end)

    def x(t):
        return X0 + (X1 - X0) * minutes(start, t) / span

    def lane_mid(lane_id):
        return TOP + story.LANE_IDS.index(lane_id) * LANE_H + 32

    lanes_bottom = TOP + LANE_H * len(story.LANES)
    bars_top = lanes_bottom + 58
    bar_gap = 36
    height = bars_top + bar_gap * len(measures) + 40

    # Which step does each moment belong to (for connectors and bar timing)?
    step_of, lane_at = {}, {}
    for k, s in enumerate(steps):
        for t in s["times"]:
            step_of.setdefault(t, k)
            lane_at.setdefault(t, s["lane"])

    css, body = [], []
    add = body.append

    def appear(name, at):  # fade in at `at` percent and stay until the loop resets
        css.append(f"@keyframes {name}{{0%,{at:.2f}%{{opacity:0}}{at + FADE:.2f}%,97%{{opacity:1}}"
                   f"100%{{opacity:0}}}}")

    # --- static parts -------------------------------------------------------
    add(f'<rect width="{W}" height="{height}" rx="12" fill="{SURFACE}"/>')
    add(f'<text x="24" y="40" font-size="20" font-weight="700" fill="{TEXT}">'
        f"Case 01 · Chest pain at 9:04 PM</text>")
    add(f'<text x="24" y="64" font-size="13" fill="{TEXT_2}">Health Systems 101 · Rosa\'s ER '
        f'visit as the hospital\'s computers recorded it. Rosa is made up. Blue dots: things that '
        f'happened. Orange bars: what the hospital measures.</text>')
    add(f'<rect x="24" y="80" width="{W - 48}" height="44" rx="8" fill="{BAND}"/>')

    t = start
    while t <= end:
        gx = x(t)
        add(f'<line x1="{gx:.1f}" y1="{TOP - 6}" x2="{gx:.1f}" y2="{lanes_bottom}" stroke="{GRID}"/>')
        add(f'<text x="{gx:.1f}" y="{TOP - 14}" font-size="12" fill="{TEXT_2}" '
            f'text-anchor="middle">{t:%H:%M}</text>')
        t += timedelta(minutes=30)

    for i, lane in enumerate(story.LANES):
        top = TOP + i * LANE_H
        add(f'<line x1="24" y1="{top + LANE_H}" x2="{X1}" y2="{top + LANE_H}" stroke="{GRID}"/>')
        add(f'<text x="24" y="{top + 28}" font-size="14" font-weight="600" fill="{TEXT}">'
            f'{escape(lane["name"])}</text>')
        add(f'<text x="24" y="{top + 46}" font-size="12" fill="{TEXT_2}">'
            f'{escape(lane["system"])}</text>')

    # --- captions: one per step, then a closing line --------------------------
    for k, s in enumerate(steps):
        a, b = pct(k), pct(k + 1)
        css.append(f"@keyframes c{k}{{0%,{a:.2f}%{{opacity:0}}{a + FADE:.2f}%,{b - FADE:.2f}%"
                   f"{{opacity:1}}{b:.2f}%,100%{{opacity:0}}}}")
        add(f'<text class="anim cap" style="animation-name:c{k}" x="40" y="108" font-size="15" '
            f'fill="{TEXT}"><tspan font-weight="700">{s["times"][0]:%H:%M}</tspan>'
            f'<tspan dx="12">{escape(s["text"])}</tspan></text>')
    appear("cend", pct(n))
    add(f'<text class="anim" style="animation-name:cend" x="40" y="108" font-size="15" '
        f'font-weight="600" fill="{TEXT}">That\'s the whole visit. Every orange bar is two '
        f'timestamps subtracted, usually from two different teams\' computers.</text>')

    # --- measurement bars, each with dotted lines to the two events it uses ---
    add(f'<text x="24" y="{bars_top - 22}" font-size="13" font-weight="700" fill="{TEXT}">'
        f'What the hospital measures</text>')
    for i, m in enumerate(measures):
        by = bars_top + i * bar_gap
        k_end = max(step_of.get(m["start"], 0), step_of.get(m["end"], 0))
        at = pct(k_end) + FADE * 1.5
        appear(f"m{i}", at)
        css.append(f"@keyframes g{i}{{0%,{at:.2f}%{{transform:scaleX(0)}}{at + 3:.2f}%,100%"
                   f"{{transform:scaleX(1)}}}}")
        bx, bw = x(m["start"]), max(x(m["end"]) - x(m["start"]), 4)
        add(f'<text x="24" y="{by + 11}" font-size="13" fill="{TEXT}">{escape(m["name"])}</text>')
        add(f'<text x="24" y="{by + 26}" font-size="11" fill="{TEXT_2}">{escape(m["jargon"])}</text>')
        add(f'<g class="anim" style="animation-name:m{i}">')
        for t_ in (m["start"], m["end"]):
            if t_ in lane_at:
                add(f'<line x1="{x(t_):.1f}" y1="{lane_mid(lane_at[t_])}" x2="{x(t_):.1f}" '
                    f'y2="{by + 6}" stroke="{CONNECTOR}" stroke-dasharray="2 3"/>')
        add(f'<rect class="anim grow" style="animation-name:g{i}" x="{bx:.1f}" y="{by}" '
            f'width="{bw:.1f}" height="12" rx="4" fill="{MEASURE}"><title>{escape(m["name"])} '
            f'({escape(m["jargon"])}): {m["start"]:%H:%M} to {m["end"]:%H:%M}</title></rect>')
        add(f'<text x="{bx + bw + 8:.1f}" y="{by + 11}" font-size="13" font-weight="600" '
            f'fill="{TEXT}">{m["value"]}</text>')
        add("</g>")

    # --- the moving "now" line ----------------------------------------------
    xs = [x(s["times"][0]) for s in steps]
    frames = [(0, 0, 0), (FADE, 0, 1)]
    for k in range(n):
        dx = xs[k] - xs[0]
        if k:
            frames.append((pct(k), dx, 1))
        hold_until = pct(k + 1) - GLIDE if k < n - 1 else pct(n)
        frames.append((hold_until, dx, 1))
    frames += [(pct(n) + FADE, xs[-1] - xs[0], 0), (100, xs[-1] - xs[0], 0)]
    css.append("@keyframes now{" + "".join(
        f"{p:.2f}%{{transform:translateX({dx:.1f}px);opacity:{o}}}" for p, dx, o in frames) + "}")
    add(f'<g class="anim nowline" style="animation-name:now">'
        f'<line x1="{xs[0]:.1f}" y1="{TOP - 4}" x2="{xs[0]:.1f}" y2="{lanes_bottom}" '
        f'stroke="{NOW}" stroke-width="1.5" stroke-dasharray="4 3"/></g>')

    # --- dots, pulse rings and labels, appearing in story order -------------
    row_end = {}
    for k, s in enumerate(steps):
        cy = lane_mid(s["lane"])
        at = pct(k)
        appear(f"s{k}", at)
        css.append(f"@keyframes r{k}{{0%,{at:.2f}%{{opacity:0;transform:scale(1)}}"
                   f"{at + 0.4:.2f}%{{opacity:.6;transform:scale(1)}}{at + 6:.2f}%,100%"
                   f"{{opacity:0;transform:scale(3.4)}}}}")
        add(f'<g class="anim" style="animation-name:s{k}">')
        for t_ in sorted(set(s["times"])):
            add(f'<circle class="anim ring pop" style="animation-name:r{k}" cx="{x(t_):.1f}" '
                f'cy="{cy}" r="6" fill="none" stroke="{EVENT}" stroke-width="2"/>')
            add(f'<circle cx="{x(t_):.1f}" cy="{cy}" r="5.5" fill="{EVENT}" stroke="{SURFACE}" '
                f'stroke-width="2"><title>{t_:%H:%M} · {escape(s["text"])}</title></circle>')

        label_text = s["short"]
        width = len(label_text) * CHAR_W
        lx, anchor = x(s["times"][0]) + 9, "start"
        if lx + width > W - 16:
            lx, anchor = x(s["times"][0]) - 9, "end"
        left = lx if anchor == "start" else lx - width
        right = lx + width if anchor == "start" else lx
        row = 0 if row_end.get((s["lane"], 0), -1) < left - 6 else (
            1 if row_end.get((s["lane"], 1), -1) < left - 6 else 0)
        row_end[(s["lane"], row)] = right
        ty = cy - 10 if row == 0 else cy + 20
        add(f'<text x="{lx:.1f}" y="{ty}" font-size="12" fill="{TEXT}" '
            f'text-anchor="{anchor}">{escape(label_text)}</text>')
        add("</g>")

    add(f'<text x="24" y="{height - 14}" font-size="11" fill="{TEXT_2}">Source: data/visit_bundle.json '
        f'(synthetic FHIR R4). Drawn and animated by timeline_chart.py, standard-library Python. '
        f'Loops every {total_s:.0f} seconds.</text>')

    style = (
        f".anim{{animation-duration:{total_s:.1f}s;animation-iteration-count:infinite;"
        f"animation-timing-function:ease-out}}"
        ".cap,.nowline,.ring{opacity:0}"
        ".pop{transform-box:fill-box;transform-origin:center}"
        ".grow{transform-box:fill-box;transform-origin:left center}"
        "@media (prefers-reduced-motion:reduce){.anim{animation:none!important}}"
        + "".join(css))

    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" font-family="{FONT}" role="img" '
        f'aria-label="Animated timeline of a made-up emergency room visit, one row per team">',
        f"<style>{style}</style>", *body, "</svg>"])


def main(bundle_path=DEFAULT_BUNDLE, out_path=DEFAULT_OUT):
    bundle = json.loads(Path(bundle_path).read_text(encoding="utf-8"))
    Path(out_path).write_text(render(bundle), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(args[0] if args else DEFAULT_BUNDLE, args[1] if len(args) > 1 else DEFAULT_OUT)
