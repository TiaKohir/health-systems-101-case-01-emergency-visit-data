# Glossary

Plain-English definitions. If one of these still doesn't make sense, that's a bug in the glossary. [Open an issue.](../../issues)

## The systems

| Term | What it means |
|---|---|
| **EHR** (electronic health record) | The main clinical software a hospital runs on. Notes, orders, results, medications, and much more live here. Often used interchangeably with *EMR*, though EHR usually implies records that can be shared across organizations. |
| **ADT** (admit, discharge, transfer) | The part of the system that tracks where a patient is: arrived, admitted, moved to a unit, discharged. Lots of other systems listen to ADT events to know a patient exists. |
| **CPOE** (computerized provider order entry) | Where clinicians place orders (labs, imaging, medications) electronically instead of on paper. |
| **LIS** (laboratory information system) | The lab's own system. It receives orders, tracks specimens, and sends results back to the EHR. |
| **RIS / PACS** | Radiology's systems. RIS handles scheduling and reports; PACS stores the images. |
| **Flowsheet** | A grid in the EHR where nurses chart repeated measurements like vitals over time. |
| **Interface engine** | Middleware that moves messages between hospital systems and translates formats along the way. When "the lab result didn't show up," this is one of the first places people look. |

## The standards

| Term | What it means |
|---|---|
| **HL7 v2** | An older messaging format where each line is a segment and fields are separated by pipe characters. It still carries a huge share of hospital traffic, especially ADT and lab results. |
| **FHIR** (Fast Healthcare Interoperability Resources) | HL7's newer standard. Data is split into *resources* (Patient, Encounter, Observation...) that you can exchange as JSON or XML over a web API. |
| **Resource** | One FHIR building block, like a single Patient or a single lab Observation. |
| **Bundle** | A FHIR resource that holds a collection of other resources, like the one-visit file in Module 01. |
| **Reference** | A pointer from one FHIR resource to another, e.g. `"Patient/rosa-example"`. |

## The vocabularies (code systems)

| Term | What it means |
|---|---|
| **LOINC** | Codes for *what was measured or asked*: lab tests, vital signs, survey questions. Example: `8867-4` = heart rate. |
| **SNOMED CT** | A large clinical vocabulary for findings, conditions, procedures, and more. Built to capture clinical meaning in detail. Example: `29857009` = chest pain. |
| **ICD-10-CM** | The US diagnosis code set used for billing and reporting. Example: `R07.89` = other chest pain. |
| **ICD-10-PCS** | The US code set for inpatient hospital procedures. |
| **CPT** | Procedure and service codes used for billing in the US, maintained by the American Medical Association. |
| **UCUM** | A standard way to write units, so `mm[Hg]` means the same thing everywhere. |

## The money

| Term | What it means |
|---|---|
| **Revenue cycle** | Everything from registering a patient to collecting payment: scheduling, eligibility checks, charges, coding, claims, denials, collections. |
| **Medical coding** | Reading the chart and translating it into standard codes (ICD-10, CPT) that a claim can carry. Often done by trained coders, not the clinician. |
| **Charge** | A line item the hospital records for a service or supply. |
| **Claim** | The bill sent to an insurer (the *payer*) asking to be paid for a visit. |
| **Payer** | Whoever pays the claim: a private insurer, Medicare, Medicaid, or the patient. |
| **Denial** | The payer refusing all or part of a claim. Hospitals have whole teams working these. |

## The operations

| Term | What it means |
|---|---|
| **Encounter** | One interaction between a patient and the health system: an ED visit, an admission, an office visit. |
| **MRN** (medical record number) | The hospital's ID for a patient. A person can have more than one MRN across organizations, and sometimes inside one. Case 02 is about this. |
| **Length of stay (LOS)** | How long a patient was there. Arrival (or admission) to discharge. |
| **Turnaround time (TAT)** | How long something took, e.g. specimen collected → result posted. |
| **Door-to-X** | Time from arrival to a specific step, like door-to-EKG. Used heavily for time-sensitive conditions. |

## The rules

| Term | What it means |
|---|---|
| **PHI** (protected health information) | Health information tied to an identifiable person. In the US, HIPAA governs how it's used and shared. This repo contains none. |
| **HIPAA** | The 1996 US law (and later rules under it) covering privacy and security of health information. |
| **Synthetic data** | Data made up to look realistic without describing any real person. Everything in this repo. |
