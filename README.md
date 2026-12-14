# Health Systems 101 · Case 01: How an Emergency Visit Becomes Data

**Health Systems 101 is a learning series on how hospitals run on data. Follow one patient. Learn the whole system.**

Case 01 follows one synthetic patient through an emergency department visit and shows how six teams and six hospital systems record it, using FHIR R4 data and plain Python. It includes a narrated video, an animated timeline and a plain-English walkthrough. No medical background required.

### The case: chest pain at 9:04 PM

At 9:04 one night, Rosa walks into an emergency room with chest pain. Over the next three hours, six teams touch her visit, and each one types into a different computer. This repo rebuilds that visit from raw hospital data so you can see how a health system actually records care.

Rosa is made up. The way her visit gets recorded is real. No medical background needed.

## Watch it (90 seconds, narrated)

<!-- To make the video play right here: edit this file on github.com, drag media/case01-demo.mp4 into the editor, and replace the line below with the link GitHub gives you. -->
[Watch the 90-second walkthrough](media/case01-demo.mp4)

## Try it in 30 seconds

You need Python 3.8 or newer. Nothing to install.

```bash
git clone https://github.com/TiaKohir/health-systems-101-case-01-emergency-visit-data.git
cd health-systems-101-case-01-emergency-visit-data
python scripts/timeline.py         # the visit as a text timeline
python scripts/timeline_chart.py   # the animated picture below
python scripts/visit_story.py      # a click-through page you open in a browser
```

![Animated timeline of Rosa's ER visit: one row per team, events appear as blue dots with plain-English captions, measured times grow as orange bars](output/visit_timeline.svg)

The picture plays the visit one step at a time, with a caption in plain English, then loops. If your system is set to reduce motion, you'll see the finished picture instead.

**Go at your own pace:** download [`output/visit_story.html`](output/visit_story.html) and open it in your browser. Press Play or use the arrow keys. Every step tells you what happened, who did it, which computer recorded it, and has a "See the real data" button that shows the exact record behind it.

**Prefer text?** `scripts/timeline.py` prints every row:

```text
WHEN          WHAT HAPPENED                                               WHO                           SYSTEM            FHIR RESOURCE
-----------------------------------------------------------------------------------------------------------------------------------------
Nov 03 21:04  Arrives in the ED: Chest pain                               Registration                  ADT               Encounter
Nov 03 21:08  Vital sign: Heart rate = 96 beats/minute                    Triage nurse                  EHR flowsheet     Observation
Nov 03 21:09  Order placed: 12-lead EKG                                   ED physician                  CPOE              ServiceRequest
Nov 03 21:13  12-lead EKG recorded                                        ED tech                       EKG cart -> EHR   DiagnosticReport
Nov 03 21:20  Blood drawn for Troponin I                                  Nurse / phlebotomy            EHR + LIS         Observation
Nov 03 22:05  Result posted: Troponin I = 0.01 ng/mL                      Lab                           LIS -> EHR        Observation
...
Nov 03 23:48  Diagnosis recorded: R07.89 Chest pain, heart ruled out      ED physician (later: coder)   EHR -> billing    Condition
Nov 04 00:20  Discharged to: Home                                         Nurse / registration          ADT               Encounter

Numbers hospitals track, computed from the timestamps above:
  - ED length of stay (arrive -> discharge): 3h 16m
  - Door-to-EKG (arrive -> EKG recorded): 9 min
  - Lab turnaround #1: Troponin I (drawn -> resulted): 45 min
```

That last block is the point of this case. Most numbers on a hospital operations dashboard are two timestamps, often from two different computers, subtracted. Once you see that, dashboards stop being magic.

---

## The relay, in one picture

```mermaid
flowchart LR
    A[Patient walks in] --> B[Registration<br/>ADT]
    B --> C[Triage vitals<br/>EHR flowsheet]
    C --> D[Doctor orders tests<br/>CPOE]
    D --> E[Lab runs the blood<br/>LIS]
    D --> F[EKG recorded]
    E --> G[Results land in the EHR]
    F --> G
    G --> H[Diagnosis and discharge]
    H --> I[Coders turn the chart into codes]
    I --> J[Claim sent to the insurer]
    J --> K[Paid, denied, or appealed]
```

Every box is a different team, and often a different piece of software. The words in caps are in the [glossary](GLOSSARY.md).

## What's in the data

[`data/visit_bundle.json`](data/visit_bundle.json) holds the whole visit as a FHIR R4 *Bundle*: one JSON file with 14 *resources* in it.

| FHIR resource | Plain English | Who usually creates it | In this visit |
|---|---|---|---|
| `Patient` | The person, plus their medical record number (MRN) | Registration | Rosa Example, MRN-000123 |
| `Encounter` | One visit, with a start, an end, and a reason | Registration (ADT system) | ED visit, 9:04 pm → 12:20 am |
| `Observation` (vital-signs) | A single measurement at the bedside | Triage nurse | Heart rate, blood pressure, temperature |
| `ServiceRequest` | An order: "please do this test" | Physician, in CPOE | EKG, troponin, repeat troponin |
| `Observation` (laboratory) | A lab result | The lab's system (LIS) | Troponin I, twice |
| `DiagnosticReport` | A study with an interpretation | Tech records it, physician reads it | 12-lead EKG |
| `Condition` | A diagnosis | Physician; a coder may refine it later | ICD-10-CM R07.89 |
| `Practitioner`, `Organization` | Who and where | Set up once, reused everywhere | Dr. Sam Sample, Example General |

Resources point at each other with `"reference"` fields, like `"subject": {"reference": "Patient/rosa-example"}`. That's how the troponin result knows whose blood it was and which visit it belongs to.

## The code

| File | What it does |
|---|---|
| [`scripts/timeline.py`](scripts/timeline.py) | Reads the bundle and prints the visit as a timeline, then computes the metrics |
| [`scripts/story.py`](scripts/story.py) | Turns the data into plain-English steps: what happened, who, which computer, where it lives in the data, why it matters |
| [`scripts/timeline_chart.py`](scripts/timeline_chart.py) | Draws the animated swimlane chart, `output/visit_timeline.svg` |
| [`scripts/visit_story.py`](scripts/visit_story.py) | Builds `output/visit_story.html`, the click-through page |
| [`tools/make_demo_video.py`](tools/make_demo_video.py) | Records the narrated demo video (maintainers only; needs extra tools) |

## Five things to notice

**1. Two clocks on every lab result.** Each lab `Observation` has `effectiveDateTime` (blood drawn) and `issued` (result posted). The gap between them is *turnaround time*, and labs get measured on it. If you build a model on lab data and use the wrong clock, your model can "see" results before the doctor did.

**2. The reason for the visit and the diagnosis use different code systems.** `Encounter.reasonCode` uses SNOMED CT (`29857009`, chest pain). `Condition.code` uses ICD-10-CM (`R07.89`). SNOMED CT is built to describe clinical meaning in detail. ICD-10-CM is what US billing and reporting run on. Same visit, two vocabularies, two jobs.

**3. Same test, two rows.** Troponin was ordered twice. If someone counts rows to answer "how many troponin tests do we run?", they're right. If they count rows to answer "how many patients got troponin?", they're wrong. Most dashboard arguments in hospitals are some version of this.

**4. Orders and results are separate things.** The `ServiceRequest` is the doctor asking. The `Observation` is the lab answering, linked back with `basedOn`. An order with no result is a real situation (cancelled, lost specimen, patient left), and someone has to chase it.

**5. Metrics are subtraction.** Length of stay, door-to-EKG, lab turnaround: each one is two timestamps from the file, subtracted. Look at `metric_spans()` in `scripts/timeline.py`.

## Try this

1. **Add a vital sign.** Copy the heart-rate `Observation` in `data/visit_bundle.json`, change the `id`, and make it respiratory rate (LOINC `9279-1`, unit `/min`; change `code.text` too). Rerun the scripts. Where did it show up?
2. **Break a reference.** Change one `"Patient/rosa-example"` to `"Patient/nobody"` and run `python -m unittest discover tests`. One test should fail and tell you which reference is dangling. Interfaces between hospital systems fail this way all the time.
3. **Slow the lab down.** Push the first troponin's `issued` time to `23:30`, then rerun `scripts/timeline_chart.py`. Watch the turnaround bar stretch. What would the ER doctor have been doing while waiting?
4. **Think it through.** The diagnosis was recorded at 11:48 pm. A professional coder might change that code days later after reading the full chart. Which one would an AI model trained on "diagnosis at discharge" be learning: the doctor's or the coder's?

---

## The series

**Health Systems 101** follows the same made-up patient through the same made-up hospital, one case a quarter. Each case is its own repo. The full list lives in [health-systems-101](https://github.com/TiaKohir/health-systems-101).

| Case | Topic | The story | When |
|---|---|---|---|
| 01 | **How an emergency visit becomes data** (you are here) | Chest pain at 9:04 PM | Dec 2026 |
| 02 | Patient identity and record matching | The woman with two records | Q1 2027 |
| 03 | Claims, billing and denials | The bill that bounced | Q2 2027 |
| 04 | Interfaces: HL7 v2 and FHIR | The result that arrived late | Q3 2027 |
| 05 | Evaluating clinical AI after go-live | The alert that cried wolf | Q4 2027 |

## Ground rules

- **Synthetic data only.** Every patient, doctor, and hospital here is made up. Nothing in this repo is PHI.
- **No vendor-confidential material.** No screenshots or training content from any EHR vendor. Public standards only (FHIR, HL7, LOINC, SNOMED CT, ICD-10-CM).
- **The values aren't clinical guidance.** Lab numbers are invented to make the data readable. Don't use them to interpret a real result.
- **Plain English first.** If a sentence needs a glossary lookup to make sense, rewrite the sentence.

## Run the tests

```bash
python -m unittest discover tests
```

## Code systems used

LOINC® is copyright Regenstrief Institute, Inc. SNOMED CT® is owned by SNOMED International. ICD-10-CM is maintained by the U.S. CDC/NCHS. Codes appear here only as examples inside synthetic data. The demo video is narrated by an AI voice (Kokoro, Apache-2.0).

## About

Made by **Tia Kohir**, Women Techmakers Ambassador, Bay Area. I've spent almost 10 years in healthcare IT: Epic consulting, BI, clinical analytics, and AI product work. More at [kohir.me](https://kohir.me).

License: [MIT](LICENSE). Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
