# ADR-0014 — Model Router Boundary

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0007, ADR-0011, ADR-0015

## Context and requirements

Core must not depend directly on a model vendor/runtime. Stage 1 may have no model or one optional local adapter. Stage 2 adds approved server models without rewriting domain services.

## Decision

A Model Router interface is mandatory in both stages. Domain/application services call typed router operations and normalized results/errors; they never call Ollama, llama.cpp, cloud APIs or model SDKs directly.

**Stage 1:** Core runs with no LLM. Router may have zero or one enabled local adapter. llama.cpp is optional only when an approved runtime/model is installed and resource checks pass. If absent, model-backed operations report unavailable. No silent cloud fallback, automatic model download or unreviewed model selection.

**Stage 2:** retain the interface and add approved server adapters. Qwen2.5-14B-Instruct remains the primary general model; Qwen2.5-Coder-14B and Qwen2.5-Coder-7B remain specialized profiles subject to capacity, provenance and license gates. Ollama remains the accepted server runtime baseline unless a later ADR supersedes it. External APIs remain disabled by default and require owner enablement and audit.

Router owns selection, capability checks, timeout/cancellation, bounded retries, normalized errors and usage/latency telemetry. It does not grant permissions. Core authorization is evaluated before and after model execution when results may trigger operations. Model output is untrusted.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Core-owned router interface + adapters | Stable boundary; optional Stage 1 model | Requires typed adapter tests | Selected |
| Direct provider calls in domain services | Fast prototype | Lock-in, duplicated policy/retry | Rejected |
| Hard-code one model | Simple demo | Core depends on model availability | Rejected |
| Defer boundary | No abstraction now | Creates dependencies to remove later | Rejected |

## Component and license evidence

llama.cpp: https://github.com/ggml-org/llama.cpp (MIT). Ollama: https://github.com/ollama/ollama (MIT). Model runtime and model-weight licenses are separate. Qwen artifacts require immutable digest, provenance and model-license ledger review. No runtime or weights are required for deterministic Core.

## Consequences

**Positive:** provider-independent domain logic; deterministic no-model tests; Stage 2 model fleet behind stable boundary.

**Trade-offs:** router contract and adapter tests must be maintained.

**Security:** secrets never enter prompts; external egress requires explicit enablement; model output cannot authorize actions.

**Resource/cost:** Stage 1 defaults to no model; no paid API required.

## Validation and acceptance criteria

Run domain tests with no adapter and with deterministic fake; prevent provider SDK imports in domain modules; test timeout, cancellation, malformed output, unavailable runtime and policy denial; verify no silent external fallback.

## Migration and exit strategy

Stage 2 adds/replaces adapters and runtime configuration without changing domain dependencies. A new runtime/provider requires separate ADR and compatibility tests.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Interface decision only; does not authorize downloads, paid APIs or runtime deployment.
