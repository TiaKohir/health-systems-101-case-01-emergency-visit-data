"""
The visit as a story, in plain English.

Turns the FHIR bundle into ordered steps a non-medical reader can follow:
what happened, who did it, which computer recorded it, where it lives in the
data, and why it matters. Used by timeline_chart.py (the animated picture)
and visit_story.py (the click-through page).

Every number in the text comes from the bundle. Change the data and the
story changes with it.
"""

import json

from timeline import category, hm, label, metric_spans, minutes, value_text, when

# One row per team. "system" is the computer they type into, jargon in brackets.
LANES = [
    {"id": "desk", "name": "Front desk", "system": "check-in system (ADT)"},
    {"id": "triage", "name": "Triage nurse", "system": "charting screen (EHR)"},
    {"id": "doctor", "name": "Doctor", "system": "ordering screen (CPOE)"},
    {"id": "tech", "name": "EKG tech", "system": "EKG machine"},
    {"id": "draw", "name": "Nurse, blood draw", "system": "chart + sample labels"},
    {"id": "lab", "name": "Lab", "system": "lab computer (LIS)"},
]
LANE_IDS = [lane["id"] for lane in LANES]

VITAL_PLAIN = {"8867-4": "heart rate", "85354-6": "blood pressure", "8310-5": "temperature"}
VITAL_SHORT = {"8867-4": "heart rate", "85354-6": "BP", "8310-5": "temp"}
ORDER_PLAIN = {
    "11524-6": ("a heart tracing (EKG)", "EKG"),
    "10839-9": ("a blood test that looks for heart damage (troponin)", "blood test"),
}


def _spoken(mins):
    """196 -> '3 hours 16 minutes'."""
    h, m = divmod(mins, 60)
    parts = ([f"{h} hour{'s' if h != 1 else ''}"] if h else []) + ([f"{m} minute{'s' if m != 1 else ''}"] if m else [])
    return " ".join(parts) or "0 minutes"


def _is_repeat(resource):
    return "repeat" in label(resource["code"]).lower()


def _raw(resource):
    """The resource as it sits in the file, for readers who want to see the real data."""
    return json.dumps(resource, indent=2)


def _events(bundle):
    """Every event as a dict, before grouping."""
    res = [e["resource"] for e in bundle["entry"]]
    enc = next(r for r in res if r["resourceType"] == "Encounter")
    arrive = when(enc["period"]["start"])
    out = []

    for r in res:
        kind = r["resourceType"]
        if kind == "Encounter":
            reason = label((r.get("reasonCode") or [{}])[0]).lower()
            out.append(dict(
                kind="arrive", lane="desk", t=arrive, short=f"Checks in: {reason}",
                text=f"Rosa walks into the emergency room with {reason}. The front desk checks her in.",
                field="Encounter.period.start",
                why="This check-in time starts every clock the hospital measures.",
                raw=[_raw(r)]))
            if r["period"].get("end"):
                leave = when(r["period"]["end"])
                out.append(dict(
                    kind="discharge", lane="desk", t=leave, short="Goes home",
                    text=f"Rosa goes home. The visit closes {_spoken(minutes(arrive, leave))} "
                         f"after she walked in.",
                    field="Encounter.period.end",
                    why="Check-in to discharge is the length of stay: the headline number "
                        "on most ER dashboards.",
                    raw=[_raw(r)]))

        elif kind == "Observation" and category(r) == "vital-signs":
            code = r["code"]["coding"][0]["code"]
            out.append(dict(
                kind="vital", lane="triage", t=when(r["effectiveDateTime"]),
                item=f"{VITAL_PLAIN.get(code, label(r['code']).lower())} {value_text(r)}",
                short_item=VITAL_SHORT.get(code, label(r["code"]).lower()),
                field="Observation (vital-signs), coded in LOINC",
                why="Each number is its own record with its own timestamp, so one quick "
                    "check becomes several rows of data.",
                raw=[_raw(r)]))

        elif kind == "ServiceRequest":
            code = r["code"]["coding"][0]["code"]
            plain, short = ORDER_PLAIN.get(code, (label(r["code"]), label(r["code"])))
            if _is_repeat(r):
                plain, short = "the same blood test again, a few hours later", "blood test again"
            out.append(dict(
                kind="order", lane="doctor", t=when(r["authoredOn"]), item=plain, short_item=short,
                field="ServiceRequest",
                why="An order is only a request. The answer arrives later as a separate "
                    "record that points back to it.",
                raw=[_raw(r)]))

        elif kind == "DiagnosticReport":
            done = when(r["effectiveDateTime"])
            out.append(dict(
                kind="ekg", lane="tech", t=done, short="Records heart tracing",
                text=f"A tech records the heart tracing (EKG), {minutes(arrive, done)} minutes "
                     f"after Rosa walked in.",
                field="DiagnosticReport.effectiveDateTime",
                why="With chest pain, every minute counts, so hospitals watch the gap from "
                    "arrival to EKG closely.",
                raw=[_raw(r)]))
            if r.get("issued"):
                verdict = r.get("conclusion", "").replace("Synthetic example: ", "").rstrip(".")
                out.append(dict(
                    kind="read", lane="doctor", t=when(r["issued"]), short="Reads the tracing",
                    text=f"The doctor reads the tracing. Verdict in this made-up example: {verdict}.",
                    field="DiagnosticReport.issued + conclusion",
                    why="Same report, second timestamp: recorded at one time, read at another.",
                    raw=[_raw(r)]))

        elif kind == "Observation" and category(r) == "laboratory":
            drawn, again = when(r["effectiveDateTime"]), _is_repeat(r)
            out.append(dict(
                kind="draw", lane="draw", t=drawn,
                short="Draws blood again" if again else "Draws blood",
                text=("A nurse draws blood again for the repeat test." if again else
                      "A nurse draws Rosa's blood for the heart-damage test."),
                field="Observation.effectiveDateTime (when the sample was taken)",
                why="Lab clock #1: the moment the sample is taken.",
                raw=[_raw(r)]))
            if r.get("issued"):
                posted = when(r["issued"])
                out.append(dict(
                    kind="result", lane="lab", t=posted,
                    short=f"{'Repeat result' if again else 'Result'}: {value_text(r)}",
                    text=f"The lab posts the {'repeat ' if again else ''}result: {value_text(r)}, "
                         f"{minutes(drawn, posted)} minutes after the blood was drawn. "
                         f"(Made-up number.)",
                    field="Observation.issued + valueQuantity",
                    why="Lab clock #2. Drawn to resulted is the lab's turnaround time.",
                    raw=[_raw(r)]))

        elif kind == "Condition":
            code = r["code"]["coding"][0]["code"]
            out.append(dict(
                kind="diagnosis", lane="doctor", t=when(r["recordedDate"]),
                short=f"Diagnosis: {code}",
                text=f"The doctor records the diagnosis: {label(r['code']).lower()}. "
                     f"It's stored as a billing code, {code}.",
                field="Condition, coded in ICD-10-CM",
                why="Billing runs on this code. A professional coder may still change it "
                    "after reading the whole chart.",
                raw=[_raw(r)]))

    return sorted(out, key=lambda e: e["t"])


def _join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def steps(bundle, within_min=5):
    """Ordered steps. Vitals taken together, or orders placed minutes apart, become one step."""
    grouped = []
    for e in _events(bundle):
        last = grouped[-1] if grouped else None
        if (last and last["kind"] == e["kind"] and e["kind"] in ("vital", "order")
                and minutes(last["times"][-1], e["t"]) <= within_min):
            last["times"].append(e["t"])
            last["items"].append(e["item"])
            last["short_items"].append(e["short_item"])
            last["raw"] += e["raw"]
        else:
            grouped.append(dict(e, times=[e["t"]], items=[e.get("item")],
                                short_items=[e.get("short_item")]))

    out = []
    for g in grouped:
        if g["kind"] == "vital":
            g["text"] = f"A nurse checks her vital signs: {_join(g['items'])}."
            short = _join(g["short_items"])
            g["short"] = short[0].upper() + short[1:]
            g["field"] = f"{len(g['items'])} × " + g["field"]
        elif g["kind"] == "order":
            g["text"] = f"The doctor orders {_join(g['items'])}."
            g["short"] = "Orders " + " + ".join(g["short_items"])
            g["field"] = g["field"] + (f" × {len(g['items'])}" if len(g["items"]) > 1 else "")
        lane = next(lane for lane in LANES if lane["id"] == g["lane"])
        out.append(dict(
            lane=g["lane"], who=lane["name"], system=lane["system"],
            times=g["times"], short=g["short"], text=g["text"], field=g["field"],
            why=g["why"], raw="\n\n".join(g["raw"])))
    return out


def measures(bundle):
    """The metrics, renamed for people who've never seen an ER dashboard."""
    out, lab_n = [], 0
    for name, start, end in metric_spans(bundle):
        if name.startswith("ED length of stay"):
            plain, jargon = "Time in the ER", "length of stay (LOS)"
        elif name.startswith("Door-to-EKG"):
            plain, jargon = "Walk-in to heart tracing", "door-to-EKG"
        else:
            lab_n += 1
            plain = "Blood test: drawn to result" if lab_n == 1 else "Repeat test: drawn to result"
            jargon = "lab turnaround time (TAT)"
        out.append(dict(name=plain, jargon=jargon, start=start, end=end,
                        value=hm(minutes(start, end))))
    return out
