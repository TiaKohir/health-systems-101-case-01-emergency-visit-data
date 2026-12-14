"""
One ER visit, as the hospital's computers see it.

Reads a synthetic FHIR R4 Bundle and prints the visit as a timeline:
when each thing happened, who usually does it, and which system it lives in.
Then it works out three numbers hospitals actually track, straight from the
timestamps.

Python 3.8+ standard library only. No installs.

    python scripts/timeline.py                      # uses data/visit_bundle.json
    python scripts/timeline.py path/to/bundle.json  # try your own synthetic bundle
"""

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUNDLE = ROOT / "data" / "visit_bundle.json"


def when(ts):
    """FHIR dateTime with offset -> aware datetime. (Avoid 'Z' for Python < 3.11.)"""
    return datetime.fromisoformat(ts)


def label(codeable):
    """Human name for a CodeableConcept: prefer .text, fall back to the first coding."""
    if not codeable:
        return "?"
    if codeable.get("text"):
        return codeable["text"]
    coding = (codeable.get("coding") or [{}])[0]
    return coding.get("display") or coding.get("code") or "?"


def first_code(codeable):
    coding = (codeable.get("coding") or [{}])[0]
    return coding.get("code", "?")


def value_text(obs):
    """Readable value for an Observation, including blood-pressure style components."""
    if "valueQuantity" in obs:
        q = obs["valueQuantity"]
        return f"{q['value']:g} {q.get('unit', '')}".strip()
    if "component" in obs:
        parts = [str(c["valueQuantity"]["value"]) for c in obs["component"] if "valueQuantity" in c]
        unit = obs["component"][0]["valueQuantity"].get("unit", "")
        return f"{'/'.join(parts)} {unit}".strip()
    return ""


def category(res):
    cats = res.get("category") or []
    return first_code(cats[0]) if cats else ""


def build_events(bundle):
    """Turn every resource into one or more (time, what happened, who, which system) rows."""
    events = []
    for entry in bundle.get("entry", []):
        r = entry["resource"]
        kind = r["resourceType"]

        if kind == "Encounter":
            events.append((when(r["period"]["start"]),
                           f"Arrives in the ED: {label((r.get('reasonCode') or [{}])[0])}",
                           "Registration", "ADT", kind))
            if r["period"].get("end"):
                dispo = label(r.get("hospitalization", {}).get("dischargeDisposition"))
                events.append((when(r["period"]["end"]),
                               f"Discharged to: {dispo}",
                               "Nurse / registration", "ADT", kind))

        elif kind == "Observation" and category(r) == "vital-signs":
            events.append((when(r["effectiveDateTime"]),
                           f"Vital sign: {label(r['code'])} = {value_text(r)}",
                           "Triage nurse", "EHR flowsheet", kind))

        elif kind == "Observation" and category(r) == "laboratory":
            events.append((when(r["effectiveDateTime"]),
                           f"Blood drawn for {label(r['code'])}",
                           "Nurse / phlebotomy", "EHR + LIS", kind))
            if r.get("issued"):
                events.append((when(r["issued"]),
                               f"Result posted: {label(r['code'])} = {value_text(r)}",
                               "Lab", "LIS -> EHR", kind))

        elif kind == "ServiceRequest":
            events.append((when(r["authoredOn"]),
                           f"Order placed: {label(r['code'])}",
                           "ED physician", "CPOE", kind))

        elif kind == "DiagnosticReport":
            events.append((when(r["effectiveDateTime"]),
                           f"{label(r['code'])} recorded",
                           "ED tech", "EKG cart -> EHR", kind))
            if r.get("issued"):
                events.append((when(r["issued"]),
                               f"{label(r['code'])} read: {r.get('conclusion', '')}",
                               "ED physician", "EHR", kind))

        elif kind == "Condition":
            events.append((when(r["recordedDate"]),
                           f"Diagnosis recorded: {first_code(r['code'])} {label(r['code'])}",
                           "ED physician (later: coder)", "EHR -> billing", kind))

    return sorted(events, key=lambda e: e[0])


def minutes(a, b):
    return int((b - a).total_seconds() // 60)


def hm(mins):
    return f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins} min"


def metric_spans(bundle):
    """Each metric as (name, start, end). A metric is just two timestamps, often from two systems."""
    res = [e["resource"] for e in bundle.get("entry", [])]
    enc = next(r for r in res if r["resourceType"] == "Encounter")
    arrive, leave = when(enc["period"]["start"]), when(enc["period"]["end"])

    spans = [("ED length of stay (arrive -> discharge)", arrive, leave)]

    ekg = next((r for r in res if r["resourceType"] == "DiagnosticReport"), None)
    if ekg:
        spans.append(("Door-to-EKG (arrive -> EKG recorded)", arrive, when(ekg["effectiveDateTime"])))

    labs = [r for r in res if r["resourceType"] == "Observation"
            and category(r) == "laboratory" and r.get("issued")]
    for i, lab in enumerate(sorted(labs, key=lambda r: r["effectiveDateTime"]), start=1):
        spans.append((f"Lab turnaround #{i}: {label(lab['code'])} (drawn -> resulted)",
                      when(lab["effectiveDateTime"]), when(lab["issued"])))
    return spans


def metrics(bundle):
    """Numbers hospitals track, as (name, readable duration)."""
    return [(name, hm(minutes(start, end))) for name, start, end in metric_spans(bundle)]


def main(path=DEFAULT_BUNDLE):
    bundle = json.loads(Path(path).read_text(encoding="utf-8"))
    patient = next(e["resource"] for e in bundle["entry"]
                   if e["resource"]["resourceType"] == "Patient")
    name = patient["name"][0]
    print(f"\nPatient: {' '.join(name['given'])} {name['family']}  "
          f"(MRN {patient['identifier'][0]['value']}, synthetic)\n")

    print(f"{'WHEN':<12}  {'WHAT HAPPENED':<58}  {'WHO':<28}  {'SYSTEM':<16}  FHIR RESOURCE")
    print("-" * 137)
    for t, what, who, system, kind in build_events(bundle):
        print(f"{t:%b %d %H:%M}  {what:<58}  {who:<28}  {system:<16}  {kind}")

    print("\nNumbers hospitals track, computed from the timestamps above:")
    for name_, value in metrics(bundle):
        print(f"  - {name_}: {value}")
    print()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BUNDLE)
