# WS17.02 — Material and lot qualification plan

**Version:** 0.2
**Class:** PUBLIC FRAMEWORK
**Status:** generic qualification method; not an order for testing or authorization to release a product.

## 1. Principle

Qualify the exact combination **material → SKU/intended use → manufacturer/supplier → site → lot → analytical method → target market**. Results from one lot or material do not transfer to another without documented equivalence.

Numerical acceptance criteria must be established separately for the exact material and intended use, based on applicable law, recognized standards, qualified safety assessment and validated methods. This public plan defines no universal numerical limits.

## 2. Qualification sequence

| Gate | Stage | Minimum evidence | Decision |
|---|---|---|---|
| G0 | Legal and safety classification | Intended use, jurisdiction, legal status, hazard data, worker exposure and cross-contamination assessment | Permitted assessment route or HOLD |
| G1 | Identity and origin | Exact form/composition, manufacturer, source, origin documents and chain of custody | Identity established; uncertainty → QUARANTINE |
| G2 | Supplier qualification | Legal status, site, quality system, traceability, change control and CAPA history | Supplier qualified only for defined scope |
| G3 | Incoming control and sample | Approved sampling plan, representative sample, seal, chain of custody and retain sample | Sample accepted for analysis |
| G4 | Baseline characterization | Identity, particle-size distribution, composition and risk-based contaminants | Baseline established |
| G5 | Controlled technical assessment | Approved material, safety gate, controls, approved method and protocol | Result for the specific test; not production authorization |
| G6 | Post-process analysis | Same identity, comparable preparation, relevant target tests | Before/after comparison without unsupported causality |
| G7 | Repeatability | Independent lots and cycles, consistent methods and recorded deviations | Reproducibility assessed within defined scope |
| G8 | Specification and release | Approved criteria, complete batch record, closed deviations/CAPA and quality authorization | RELEASED only for exact SKU/lot/use |
| G9 | Claims and commercial use | Verifiable primary report, disclosure rights, legal/regulatory review and approved wording | Approved claim or NOT FOR USE |

## 3. Method suitability and comparison

- Before/after comparison uses the same method or documented equivalent methods.
- Control samples require verified identity and chain of custody.
- Dispersion, preparation and measurement conditions must be recorded.
- Laboratory results do not replace material/lot identification.
- Molecular-weight distribution is not particle-size distribution.
- Instrument calibration or setup with a reference material is not a measurement of the test product.
- Non-detection is not proof of absolute absence; state the method and detection/quantification limits.
- A functional claim requires a separate method relevant to the exact intended use.

## 4. Decisions and statuses

- **PASS:** all approved criteria for the exact lot are met.
- **CONDITIONAL:** further checks are required; use remains limited by a documented quality decision.
- **QUARANTINE:** identity, documents, safety review or results are incomplete.
- **REJECT:** a criterion fails or identity/traceability is not established.
- **REQUALIFICATION:** supplier, site, origin, lot, method, specification or process changes.

No status automatically transfers to another SKU, market or intended use.

## 5. Close evidence gaps without initiating external work

| Priority | Action | Required output | Boundary |
|---|---|---|---|
| P0 | Inventory original reports and records already held by the owner | Restricted document inventory with owner, date and evidence status | Do not upload originals to Git or send them to third parties |
| P0 | Match each document to its exact material and lot | Traceability matrix | No cross-lot transfer |
| P1 | Review analytical method suitability and sample identity | Method suitability assessment | Do not reconstruct missing raw data |
| P1 | Separate measured results, owner-reported information and estimates | Updated controlled evidence register | No status promotion without a primary report |
| P2 | Identify missing tests | Preliminary test plan with rationale | No test orders without separate authorization |
| P3 | Link verified results to claims | Claims approval matrix | No external claims before legal and owner approval |

## 6. Controlled storage

Completed evidence records, numerical results, original reports, sample identities, customer material and process data belong only in a separately controlled store with access controls, audit, backup and verified recovery. This public framework contains no project-specific evidence or know-how.

**Boundary:** this plan does not authorize purchases, testing, sample transfer, laboratory/supplier contact or product release.
