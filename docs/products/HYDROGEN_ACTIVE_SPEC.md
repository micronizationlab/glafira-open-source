# ВодородАктив — product knowledge specification

**Status:** migrated owner business context; documentation only. This is not a product implementation or a medical claim approval.

## Purpose and scope

ВодородАктив is an owner business/product domain focused on hydrogen-related products and their scientific/product information. The current business context includes marketplace sales (including Ozon), product SEO/content and a scientific evidence pipeline for a future `/diseases/` knowledge area.

The knowledge system must keep four separate layers:
1. Product facts: SKU, composition, packaging, batch, quality documents, instructions, price and stock — only from owner-controlled source records.
2. Chemistry/mechanism: explain the underlying chemistry accurately and distinguish established chemical reactions from biological or clinical claims.
3. Scientific evidence: indexed papers, reviews, guidelines and standards with DOI/URL, publication date, study type, population, limitations and evidence quality.
4. Commercial content: product pages, SEO, marketplace copy, FAQ and campaign drafts derived only from approved product facts and reviewed claims.

## Initial research hypothesis to preserve

The legacy project discussed magnesium reacting with gastric acid to form magnesium chloride and hydrogen:
`Mg + 2HCl → MgCl₂ + H₂`.

This is a chemical reaction concept for research tracking, not evidence by itself of a clinical benefit, safe hydrogen dose, treatment effect or product efficacy. Any proposed physiological mechanism or disease-related claim must be separately supported by suitable human evidence and reviewed for regulatory compliance before publication.

## Evidence pipeline

- Build a disease/topic index only from verifiable scientific literature and authoritative clinical sources.
- Store DOI, PMID where available, canonical URL, publication date, study design, species/population, sample size, intervention/exposure, comparator, outcomes, limitations and evidence certainty.
- Distinguish in-vitro, animal, observational, mechanistic and randomized clinical evidence.
- Preserve negative/null findings and contradictory evidence.
- Never convert a mechanistic hypothesis or preliminary study into a treatment claim.
- Track claim → supporting evidence → allowed wording → reviewer → review date.
- Re-check evidence when guidelines, product formulation or source documents change.

## Commercial and data boundaries

- No invented ingredients, specifications, certificates, approvals, efficacy, safety, availability, price, stock or delivery commitments.
- No diagnosis, prescribing or individualized treatment advice. Medical questions are escalated to the Medical Guide role.
- No automatic edits to Ozon or other marketplace listings, no ad spending, repricing, order/refund actions or customer outreach without explicit scoped approval.
- Separate the ВодородАктив knowledge base from other brands and businesses.
- Respect source licenses, marketplace terms and personal-data minimization.

## Pre-implementation acceptance package

1. Owner-approved product/SKU catalogue schema and source-of-truth mapping.
2. Evidence register and citation/claim provenance schema.
3. Synthetic examples covering valid, weak, contradictory and unsafe claims.
4. SEO/content templates that do not overstate evidence.
5. Marketplace capability/permission matrix.
6. Privacy, security, legal and advertising-claims review.
7. Tests for source traceability, uncertainty, no fabricated product facts and no unsupported medical claims.

## Source and migration note

This specification consolidates owner-provided project context and the prior GLAFIRA project discussion. No legacy app code, credentials, marketplace integrations or undocumented product data are imported.
