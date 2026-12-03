# Model Weights and Runtime License Ledger

**Status:** ledger schema and review process; no model weights are approved for bundling, redistribution or commercial use.

## 1. Separate license domains

A deployment may contain separately licensed runtime code, model weights, tokenizer/vocabulary, configuration, adapters/LoRA, quantized derivatives, safety classifiers, embedding models and speech/voice assets. A permissive runtime license does not grant rights to weights. Quantization or conversion does not automatically remove upstream restrictions.

## 2. Required fields per exact artifact

Record model family and exact revision; upstream source URL; file names, hashes, size, format, quantization and conversion provenance; weight license and archived terms; acceptable-use policy; commercial-use eligibility/thresholds; redistribution, hosting, sublicensing and derivative-weight terms; attribution, notices and trademarks; geographic/user/field-of-use restrictions; tokenizer/config/adapter/safety model terms separately; supported OS/architecture/runtime; reviewer, evidence, date and recheck trigger; approved use modes; and status (unreviewed, under-review, approved-with-conditions, rejected, expired).

## 3. Candidate register

| Candidate family | Exact artifact/revision | Terms verified? | Commercial/redistribution review | Status |
|---|---|---|---|---|
| Llama family | Not selected | No | Required per exact release | Unreviewed |
| Qwen family | Not selected | No | Required per exact release | Unreviewed |
| Gemma family | Not selected | No | Required per exact release | Unreviewed |
| Other candidates | Not selected | No | Required per exact release | Unreviewed |

These names are discovery leads only, not findings about current terms of any specific release.

## 4. Approval gate

Do not bundle, redistribute, advertise as commercially usable or host weights for third parties until the exact artifact and attached terms are reviewed. Record permitted use modes and conditions in an ADR and artifact ledger. Recheck on model revision, terms change, distribution-channel change or commercial-scale change.

## 5. Related ledgers

LICENSE_POLICY.md governs the project license and third-party software/source dependencies. docs/dependencies/dependency-ledger.csv records software and native runtime dependencies. This ledger governs model weights and associated model assets. The design asset ledger does not replace model-specific review.

This is a compliance workflow, not legal advice. Ambiguous terms require qualified legal review.
