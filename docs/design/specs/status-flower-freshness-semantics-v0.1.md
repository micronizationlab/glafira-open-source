# Status flower freshness semantics v0.1

**Status:** presentation contract only. The flower is not an authority proof.

## Display states
| State | Meaning | Safe presentation |
|---|---|---|
| fresh | Recently confirmed status is available | “Current” |
| stale | Last known status may be outdated | “Status may be out of date” |
| pending | Confirmation is outstanding | “Waiting for confirmation” |
| revoked | Authority reports revocation | “Access revoked” |
| expired | Authority reports expiry | “Expired” |
| unknown | No reliable status is available | “Status unavailable” |

## Accessibility and interaction
- Status must never rely on color alone. Pair shape/icon treatment with visible text and an accessible label.
- Provide a tooltip or equivalent accessible description for freshness state.
- No animation is required to understand a state. Respect reduced-motion preferences.
- Do not imply fresh status from a local cache alone.

## Asset and authority
- Use the real owner-approved GLAFIRA SVG asset; no external SVG loading or remote image source.
- Flower rendering is a presentation primitive only. Mother Core is the sole authority; Core Lite is a dev/test harness only; Bridge is authenticated transport only.
- Freshness source and timestamp mechanism remain **UNKNOWN**. UI displays only a contract state confirmed by the authority boundary.

**Rollback:** remove this documentation file.