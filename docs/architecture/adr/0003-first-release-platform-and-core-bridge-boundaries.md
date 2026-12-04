# ADR-0003: First-release platform scope and Core/Bridge/Desktop boundaries

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Related decisions:** Q84 (recorded in PR #52); owner survey decisions Q85–Q86; ADR-0001; ADR-0002
- **Scope:** GLAFIRA Open Source repository only

## Context and requirements

The owner supplied follow-up answers to the GLAFIRA Open Source architecture survey. The decisions must be recorded without importing architecture, code, dependencies or assumptions from the separate legacy `glafira-ai-hub` project.

The first release must work without mandatory cloud infrastructure. Its supported platform set and minimum Android device profile must be explicit. The architecture must distinguish the Core's internal modules, the transport boundary and the user-facing Desktop application.

## Decision

### 1. First-release platforms — owner decision Q85

The owner selected **option 2**:
- First-release user platforms: **Windows Desktop and Android**.
- Android reaches the local environment over the home Wi-Fi / local LAN.
- Mandatory cloud infrastructure is not required.
- **iOS and Windows Agent** are later-stage deliverables, not first-release requirements.
- A **Web client is excluded** from the first-release platform scope.

This decision refines the previously accepted Q84 local-first deployment decision recorded in PR #52: Q84 establishes that a mandatory remote server/cloud is not required; Q85 establishes Windows Desktop and Android as first-release clients and permits their local-LAN connection over home Wi-Fi. This does not require public-internet access or a cloud service. Cross-device data synchronization beyond the client/server interaction, process topology, server packaging, network protocol and hosting product remain separately specified.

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


## Follow-up clarification: current two-application test deployment (2026-12-04)

The first-release platform decision remains Windows + Android and the Bridge boundary remains a logical transport layer, not a mandatory separate server executable. The owner has since specified the concrete current integration-test pair: GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop. Mother Desktop contains a small local Mother core; Android contains its own mobile core; each has local SQLite; Bridge connects them using REST + WebSocket. No third separately deployed GLAFIRA Server application is required in this test configuration. The detailed offline and synchronization policy is accepted in [ADR-0005](0005-android-mother-desktop-sync-policy.md).

This clarification does not automatically equate Mother Desktop with the separate GLAFIRA Desktop or Mother Console product definitions elsewhere in the repository.