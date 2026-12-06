# ADR-0003: First-release platform scope and Core/Bridge/Desktop boundaries

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Related decisions:** Q84 (recorded in PR #52); owner survey decisions Q85–Q86; ADR-0001; ADR-0002
- **Scope:** GLAFIRA Open Source repository only

## Owner clarification — initial server host (2026-12-06)

The Stage 1 server runs on the owner's own computer. This resolves physical ownership/placement but does not select an operating system, process supervisor or hardware capacity. The server-hosted Mother Core, PostgreSQL and Ollama runtime remain separate processes from the Server Desktop client, even if they run on the same physical computer.

## Context and requirements

The owner supplied follow-up answers to the GLAFIRA Open Source architecture survey. The decisions must be recorded without importing architecture, code, dependencies or assumptions from the separate legacy `glafira-ai-hub` project.

The first release must work without mandatory cloud infrastructure. Its supported platform set and minimum Android device profile must be explicit. The architecture must distinguish the Core's internal modules, the transport boundary and the user-facing Desktop application.

## Decision

### 1. First-release platforms — owner decision Q85

The owner selected **option 2** for the first-release platform set:
- Stage 1 user-facing applications: **GLAFIRA Android and GLAFIRA Server Desktop (Windows)**.
- Android and Server Desktop are authenticated clients of the server-hosted GLAFIRA Mother main Core under the owner-approved 2026-12-05 topology.
- The server is runtime infrastructure, not a third user-facing application. **The owner's own computer is the initial physical server node**; no rented server or paid cloud is required. Exact OS, CPU/GPU/RAM/storage and process supervisor remain inventory and validation details, not owner-decision blockers.
- **iOS, ordinary GLAFIRA Desktop as a separate Stage 1 application, Windows Agent and Web** are not Stage 1 user-facing application deliverables. Ordinary GLAFIRA Desktop is a later profile of the shared modular desktop codebase; Agent is subordinate execution infrastructure.
- The Stage 1 topology does not authorize local authoritative Mother cores on Android or Windows, a local Mother sidecar in Server Desktop, or automatic client authority failover.

The earlier Q84 wording that a mandatory remote server/cloud is not required is superseded insofar as it could be read to remove the server-hosted Mother runtime from Stage 1. The accepted topology requires server-hosted Mother infrastructure, but it does not select a paid provider, public-cloud product or rented server. Do not equate “no mandatory paid cloud provider” with “no server runtime.”

### 2. Minimum Android device — owner decision Q86

The owner selected their weakest Android device as the minimum reference profile:
- Device: **Realme 8i (RMX3151)**.
- RAM: **4 GB**.
- Storage: **128 GB**.
- OS: **Android 13 / realme UI**.

This is the minimum reference device for resource and compatibility testing. It does not waive battery, thermal, performance, lifecycle, accessibility or security acceptance tests. Exact CPU/SoC-specific thresholds and benchmark pass criteria remain to be measured and documented.

### 3. Core Foundation

**Owner choice: option 2.** Core Foundation is an internal submodule of **GLAFIRA Core**, not a separate application or independent product.

### 4. Bridge

**Owner choice: option 3.** GLAFIRA Bridge is a separate transport layer used by:
- GLAFIRA Core;
- GLAFIRA Android;
- GLAFIRA Desktop;
- Windows Agent.

Bridge is an explicit transport boundary. This decision does not, by itself, mandate a separate executable, service, server, deployment unit or hosting topology.

### 5. GLAFIRA Desktop

GLAFIRA Desktop is a **standalone application** with its own user interface. It communicates with and uses Core through Bridge. It is not merely a screen embedded inside Core.

## Alternatives considered

| Concern | Selected direction | Alternatives not selected for this baseline |
|---|---|---|
| First-release platforms | Windows Desktop + Android | Android-only; adding iOS, Windows Agent or Web to the first release |
| Core Foundation | Internal Core submodule | Separate application/product or independent authority |
| Bridge | Separate transport layer | Transport responsibilities hidden inside Core |
| Desktop | Standalone application using Core via Bridge | Desktop UI embedded into Core or treated as a passive view with no independent app boundary |

The selected directions reflect the owner's explicit choices. They are not claims that implementation is complete.

## Component and license evidence

- No new third-party dependency, framework, runtime, model or license is selected by this ADR.
- Existing stack decisions remain governed by ADR-0001 and ADR-0002.
- Bridge protocol, wire format, authentication details, compatibility policy and physical deployment remain governed by their own specifications and evidence gates.

## Consequences

### Positive
- First-release scope is bounded to Windows Desktop and Android.
- The minimum Android test device is concrete and reproducible.
- Core Foundation, Bridge and Desktop have distinct architectural responsibilities.
- The local-LAN path does not create a mandatory cloud dependency.

### Trade-offs
- Windows Desktop and Android require coordinated releases and contract compatibility.
- The 4 GB RAM Android baseline imposes strict model, memory, thermal and background-work budgets.
- Bridge requires versioned contracts and explicit transport-level failure/reconnect behavior.

### Security and privacy
- Bridge is a transport boundary, not a substitute for Core authorization.
- Android and Desktop must authenticate and authorize requests under the accepted Core/security contracts.
- Local-LAN availability must not be treated as trust or permission.

### Performance, resource use and cost
- Android validation must use the Realme 8i minimum profile.
- Local-LAN operation avoids making a paid cloud service a first-release prerequisite.
- Device battery, thermal and memory behavior must be measured on the minimum profile.

## Validation and acceptance criteria

- Verify Windows Desktop and Android build/release paths independently.
- Verify Android-to-local-environment connectivity over home Wi-Fi / LAN, including reconnect and loss-of-network behavior.
- Verify the first-release user journey without mandatory cloud access.
- Run memory, startup, inference, battery and thermal measurements on Realme 8i (RMX3151), 4 GB RAM, Android 13.
- Verify that Core Foundation remains inside Core's module boundary.
- Verify that Bridge is used as the transport boundary by Core, Android, Desktop and Windows Agent.
- Verify that Desktop is packaged and launched as a standalone application with its own UI.

No implementation or test is declared complete by recording these requirements.

## Migration and exit strategy

- iOS and Windows Agent may be added later without changing the first-release commitment; they must use the accepted contracts and Bridge boundary.
- Web remains outside the first-release scope; any later Web client requires a separately approved scope decision.
- Bridge protocol or deployment changes require versioned compatibility and migration plans.
- Changes to the minimum device profile or first-release platform set require a new explicit owner decision and updated ADR.

## Approval

- **Owner decision:** Q85 option 2; Q86 weakest-device profile; Core Foundation option 2; Bridge option 3; GLAFIRA Desktop standalone application.
- **Decision date:** 2026-12-04
- **Conditions:** implementation remains subject to existing security, compatibility, resource, validation and release gates.


## Follow-up clarification: Stage 1 application naming and server topology (2026-12-05)

The Windows first-release client is **GLAFIRA Server Desktop**. It is a full desktop client containing ordinary desktop user-facing capabilities plus approved server-administration modules. The later ordinary **GLAFIRA Desktop** is a profile/build of the same modular codebase that excludes server-administration modules. It is not a separate Stage 1 application.

The **GLAFIRA Mother main Core** runs on the server together with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces. Android and Server Desktop connect to this server-hosted authority through authenticated service boundaries. The server is infrastructure, not a third user-facing application.

The earlier 2026-12-04 test-topology clarification describing a local Mother Core sidecar in Windows Mother Desktop, a separate Android local Core, two independent SQLite authorities and REST + WebSocket synchronization between those local cores is superseded for Stage 1. No local authoritative Mother Core or silent authority failover is permitted on either client.

Bridge remains a logical authenticated transport/synchronization boundary; its exact protocol and deployment details belong in the owning API/Bridge contracts. The canonical P0.1 ADR/topology baseline governs conflicts between this ADR and later owner-approved topology decisions.