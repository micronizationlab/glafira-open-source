# Runbook: Android Battery Drain

**Default severity:** SEV3; raise to SEV2 when release materially degrades usability or causes repeated ANRs/crashes.
**Autonomy:** stop affected rollout when an approved release threshold is breached; never silently disable resource guards.

1. Identify app version, device/OS cohort, battery/resource guard events and time window.
2. Collect privacy-safe diagnostics only; do not request prompts, memory contents or personal files.
3. Compare CPU, wake locks, network activity, background scheduling, thermal state and inference duty cycle.
4. Reproduce on a named test device and record toolchain/build identifiers.
5. Disable implicated feature flag only through an approved control and only if safe.
6. Fix measured cause and add deterministic regression/performance test.
7. Verify battery, crash and ANR behavior before widening rollout.

**Exit gate:** cause addressed, resource tests pass and release owner approves rollout.
