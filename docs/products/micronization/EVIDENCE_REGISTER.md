# WS17.02 — Technical evidence register

**Version:** 0.2
**Class:** PUBLIC FRAMEWORK
**Status:** generic evidence-control method; contains no project-specific products, customers, suppliers, batch records, prices or confidential laboratory results.

## 1. Evidence statuses

| Status | Rule |
|---|---|
| **MEASURED** | A primary signed report is available; sample/lot, method, instrument, date and laboratory are traceable; the method scope supports the claim. |
| **OWNER-REPORTED** | An internal record reports a result or document, but the primary source has not been independently verified. |
| **ESTIMATE** | A calculation or model; not a measurement. |
| **NOT MEASURED** | No sufficient result exists for the exact material/SKU/lot. |
| **NOT EVIDENCE** | The artifact concerns a different material, metric or method and does not support the claim. |
| **NOT FOR USE** | The claim is quarantined pending evidence and approval. |

A protocol number or citation is not equivalent to an available primary report. Do not promote OWNER-REPORTED to MEASURED without the source document and traceability.

## 2. Controlled evidence record

Specific portfolio entries and primary evidence are maintained only in a restricted evidence store. This public file defines the required fields, not the contents of any project record.

| Field | Required content |
|---|---|
| Evidence ID | Opaque stable identifier |
| Exact material / SKU / intended use | Reference to controlled specification |
| Manufacturer / supplier / site | Verified controlled-record references |
| Lot / sample ID | Traceable identifiers |
| Evidence type | Identity / PSD / assay / safety / microbiology / cleaning / other |
| Primary source | Controlled document reference and hash |
| Method and version | Exact analytical or test method |
| Instrument / laboratory | Traceable record |
| Date / analyst / reviewer | Auditable metadata |
| Result and uncertainty | Stored only in the restricted source record |
| Rights and disclosure class | Owner and permitted-use determination |
| Status | One of the statuses in §1 |
| Review trigger | Event or date requiring reassessment |

## 3. Artifacts that do not prove the claimed property

| Artifact | Status | Reason |
|---|---|---|
| Instrument setup using a reference material instead of the test sample | **NOT EVIDENCE** | Setup does not establish the product's measured property. |
| Sample with unverified identity or chain of custody | **NOT EVIDENCE** | The tested object cannot be reliably linked to the claimed material or lot. |
| Molecular-weight distribution used as particle-size distribution | **NOT EVIDENCE** | These are different measured properties. |
| Citation to a protocol without the full report | **CITATION ONLY** | Does not establish results, method, sample, controls or conclusions. |
| Bibliographic index without the full study and protocol | **BIBLIOGRAPHIC ONLY** | Does not establish study design or causal inference. |

## 4. Minimum record for particle-size distribution

A PSD record suitable for comparison requires:
- exact material, SKU, lot and sample identifier;
- date, laboratory, instrument and method version;
- dispersion and sample-preparation method;
- reported distribution metrics and units;
- replicates, uncertainty/variation and raw data;
- control sample and comparison conditions where a comparative claim is made;
- full primary report and rights to use it.

Results from different methods or laboratories are not directly comparable without a documented equivalence assessment.

## 5. Prioritization

1. **P0 — identity and safety:** material/lot identity, origin, hazards and cross-contamination.
2. **P1 — reproducible measurement:** primary report, method, preparation, laboratory, raw data and repeatability.
3. **P2 — composition and functional properties:** assay, impurities, stability and tests relevant to a defined claim.
4. **P3 — commercial qualification:** verified yield, throughput, analytical cost and customer specification.

This public framework does not authorize tests, purchases, laboratory requests, supplier contact or product release.
