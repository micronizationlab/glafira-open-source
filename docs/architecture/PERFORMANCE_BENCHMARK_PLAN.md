# Performance, Memory, Startup and Energy Benchmark Plan

**Status:** measurement plan; no numerical SLO is approved until minimum hardware profiles are selected and baselines measured.
**Owners:** WS11 defines evidence format; WS02 supplies model/runtime instrumentation; each product owner runs platform tests.

## Test matrix

| Target | Required profile |
|---|---|
| Android | Weakest supported physical device, representative mid-range device; include low-memory pressure |
| iOS | Oldest supported iPhone and representative current device |
| Windows Desktop | Minimum supported CPU/RAM/no-GPU profile and representative GPU profile |
| Mother Console | Minimum supported Windows profile, tested separately from Desktop |
| Mother | CPU-only host and optional GPU host; single-node self-hosted baseline |
| Agent | Minimum supported Windows and Linux server/node profiles once OS support is approved |

Record exact hardware, OS/build, power mode, thermal state, runtime, model file/hash, quantization, context length, compiler/toolchain and test dataset.

## Measurements

- Cold launch to first interactive frame; warm launch; login-to-ready; service start-to-healthy.
- Model download, load, first-token and unload time; time-to-first-token and full response p50/p95.
- Peak and steady-state RSS/working set; model/KV cache size; storage growth and cache eviction.
- CPU/GPU utilization, peak temperature, thermal throttling, OOM/crash rate.
- Mobile battery drain per fixed workload and idle/background drain over a fixed observation window.
- Network bytes per operation, reconnect latency, offline queue growth and sync cost.
- Mother throughput, queue wait, concurrent tasks, tokens/sec, CPU/GPU/RAM and cost per completed task.
- Agent per-task resource use, enforcement overhead, cancellation latency and idle service overhead.

## Workload suite

1. App shell launch with model disabled.
2. Deterministic local command and local database read/write.
3. Short local inference at fixed prompt/context/output sizes.
4. Longer local inference at fixed context/output sizes.
5. Remote inference over LAN and constrained network.
6. Offline operation and reconnect/reconciliation.
7. Backup and restore at small, medium and representative large data volumes.
8. Agent bounded task with resource budget and cancellation.
9. Idle foreground/background and overnight server idle.

## Method

- Use at least 10 warm repetitions and 5 cold repetitions per scenario where practical; report median, p95 and range, not only best result.
- Keep prompt, model hash, quantization, context, decoding parameters and network conditions fixed for comparisons.
- Run battery tests from comparable charge/temperature conditions and disable unrelated background workloads.
- Separate model load time from inference latency; separate app startup from optional subsystem startup.
- Capture raw machine-readable results (JSON/CSV) with environment metadata and test logs.
- Repeat regressions on the same device profile; do not compare results from different hardware without normalization.
- Test with model disabled to prove deterministic core remains responsive and lightweight.

## Acceptance policy

First establish baselines on the minimum supported hardware. Then owner-approved SLOs must specify cold/warm startup, idle/peak RAM, p95 latency, battery budget, storage/network ceiling, server concurrency and Agent task limits. No hard-coded performance claim is accepted without reproducible artifacts and a test environment description.


## Android local-first acceptance additions

The first benchmark gate is the Local AI Runtime v0.1 vertical slice. Include a model-disabled cold launch, airplane-mode command/memory path, no-network egress audit, low-memory pressure, low battery, thermal throttling, background/foreground transitions, process death/restart, cancellation during native inference, corrupt model artifact and backup/restore.

Report time-to-interactive separately from model download/load and time-to-first-token. The proposed cold interactive target under 5 seconds is a hypothesis to measure on a named minimum device, not an approved SLO. Report zero observed crashes only with the exact test corpus, run count and environment; do not generalize it into an absolute guarantee. Attach raw JSON/CSV results and device/build metadata.

See [Local AI Runtime v0.1](LOCAL_AI_RUNTIME_V0_1_PLAN.md) for the full acceptance gate and rough engineering estimate.
