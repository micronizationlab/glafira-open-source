# Upstream license and NOTICE evidence — 2026-12-15

**Baseline:** `main` at `22ac61b94869cbe4b75f063172b74abe3ed99c77` (after PR #800).
**NOTICE status:** `notices pending`. No root `NOTICE` is created.
**Purpose:** preserve exact versioned upstream license texts where retrieved, and make every currently inventoried SBOM component's text status explicit.

## 1. Inventory boundaries

The four checked-in CycloneDX 1.7 inventories contain 777 component records:
- Core Lite: 24
- Desktop Node: 84
- Desktop Rust: 444
- Android Gradle: 225

All 777 records have unique PURLs in these SBOM files. The curated `docs/dependencies/dependency-ledger.csv` contains 35 rows and is not a complete per-component ledger for the 777 SBOM records. The existing structural license checker relies on unique PyPI package rows for lock/hash matching; appending a second PyPI row for each SBOM component would trigger its duplicate-package validation. This change therefore preserves the 35 curated rows and adds a separate per-PURL evidence appendix rather than weakening or changing the checker.

## 2. Exact upstream texts preserved

Version-pinned source texts have been copied verbatim into `docs/licenses/upstream/`:

| Component/version | Retrieved text |
|---|---|
| Gradle 8.9 | `gradle-8.9-LICENSE.txt` |
| altgraph 0.17.5 | `altgraph-0.17.5-LICENSE.txt` |
| argon2-cffi-bindings 25.1.0 | `argon2-cffi-bindings-25.1.0-LICENSE.txt` |
| argon2-cffi 25.1.0 | `argon2-cffi-25.1.0-LICENSE.txt` |
| cffi 2.1.1 | `cffi-2.1.1-LICENSE.txt` |
| cryptography 46.0.5 | `cryptography-46.0.5-LICENSE-APACHE.txt`; `cryptography-46.0.5-LICENSE-BSD.txt` |
| packaging 26.3 | `packaging-26.3-LICENSE-APACHE.txt`; `packaging-26.3-LICENSE-BSD.txt` |
| pycparser 2.23 | `pycparser-2.23-LICENSE.txt` |
| pyinstaller-hooks-contrib 2026.10 | `pyinstaller-hooks-contrib-2026.10-LICENSE.txt` |
| setuptools 80.9.0 | `setuptools-80.9.0-LICENSE.txt` |
| platformdirs 4.14.10 | `platformdirs-4.14.10-LICENSE.txt` |
| Pydantic 2.14.4 | `pydantic-2.14.4-LICENSE.txt` |
| certifi 2026.11.20 | `certifi-2026.11.20-LICENSE.txt` |
| lightningcss 1.33.0 | `lightningcss-1.33.0-LICENSE.txt` |
| cssparser 0.38.0 | `cssparser-0.38.0-LICENSE.txt` |
| unicode-ident 1.0.27 | Unicode-3.0, MIT and Apache-2.0 texts, each stored separately |
| aho-corasick 1.1.5 | MIT text stored; upstream alternative Apache text not yet collected |
| anyhow 1.0.105 | MIT and Apache-2.0 texts stored separately |
| bitflags 2.13.2 | MIT and Apache-2.0 texts stored separately |
| async-channel 2.5.0 | MIT and Apache-2.0 texts stored separately |
| atomic-waker 1.1.2 | MIT and Apache-2.0 texts stored separately |
| base64 0.21.7, 0.22.1 and 0.23.1 | MIT and Apache-2.0 texts stored separately for each release |
| bumpalo 3.20.4 | MIT and Apache-2.0 texts stored separately |
| Vite 8.4.1 | exact upstream LICENSE text stored |
| annotated-types 0.8.0 | exact MIT text stored |
| AnyIO 4.16.0 | exact MIT text stored |
| h11 0.16.0 | exact MIT text stored |
| idna 3.21 | exact BSD-3-Clause text stored |
| sniffio 1.3.1 | exact MIT alternative stored; Apache alternative outstanding |
| typing-inspection 0.4.5 | exact MIT text stored |
| Click 8.5.1 | exact BSD text stored |
| FastAPI 0.165.1 | exact MIT text stored |
| HTTPcore 1.0.9 | exact BSD text stored |
| HTTPX 0.29.0 | exact BSD text stored |
| OpenTelemetry API 1.46.0 | exact Apache-2.0 text stored |
| Starlette 1.10.0 | exact BSD text stored |
| typing-extensions 4.16.0 | exact PSF-2.0 text stored |
| csstype 3.2.4 | exact MIT text stored |
| detect-libc 2.1.2 | exact Apache-2.0 text stored |
| postcss 8.5.35 | exact MIT text stored |
| nanoid 3.3.20 | exact MIT text stored |
| source-map-js 1.3.0 | exact BSD-3-Clause text stored |
| rolldown 1.3.4 and platform binding packages | exact MIT text stored from the matching release |
| TypeScript 7.0.2 and platform packages | exact Apache-2.0 text stored from the matching release |
| React 19.3.1 (React, React DOM, Scheduler) | exact MIT text stored from the release tag |
| Vite plugin-react 6.3.1 | exact MIT text stored from the package release tag |
| fsevents 2.3.3 | exact MIT text stored |
| picomatch 4.0.7 | exact MIT text stored |
| tinyglobby 0.2.17 | exact MIT text stored |
| cfg-if 1.0.5 | MIT and Apache-2.0 texts stored separately |
| crc32fast 1.5.6 | MIT and Apache-2.0 texts stored separately |
| annotated-doc 0.0.7 | exact MIT text stored |
| autocfg 1.5.2 | MIT and Apache-2.0 texts stored separately |
| arbitrary 1.5.0 | MIT and Apache-2.0 texts stored separately |
| getrandom 0.2.17 | MIT and Apache-2.0 texts stored separately |
| cc 1.14.0 | MIT and Apache-2.0 texts stored separately |
| flate2 1.1.11 | MIT and Apache-2.0 texts stored separately |
| futures 0.3.34 family | MIT and Apache-2.0 texts stored separately |
| crossbeam-utils 0.8.23 | MIT and Apache-2.0 texts stored separately |
| crossbeam-channel 0.5.17 | MIT and Apache-2.0 texts stored separately |
| bytes 1.12.2 | exact MIT text stored |
| bytemuck 1.25.2 | MIT, Apache-2.0 and Zlib texts stored separately |
| byteorder 1.5.1 | MIT and Unlicense texts stored separately |
| fastrand 2.5.0 | MIT and Apache-2.0 texts stored separately |
| gtk-rs-core 0.22.11 | exact MIT text stored; mapped to six same-release GTK Rust crates |
| gtk3-rs 0.19.0 | exact MIT text stored; mapped to seven same-release GTK3 Rust crates |
| fdir 6.5.0 | exact MIT text stored |
| picocolors 1.1.1 | exact ISC text stored |
| Tauri API 2.13.0 | MIT and Apache-2.0 texts stored separately |
| Tauri CLI 2.13.0 and same-version platform packages | MIT and Apache-2.0 texts stored separately |
| Tauri updater 2.13.3 | MIT and Apache-2.0 texts stored separately |
| Uvicorn 0.55.0 | exact BSD-3-Clause text stored |

The corresponding upstream source URLs are recorded in the updated dependency ledger or `docs/dependencies/sbom-notice-evidence.csv`. The follow-up collection added exact release-tagged Rust license texts for aho-corasick, anyhow, bitflags, async-channel, atomic-waker, base64 and bumpalo; where SPDX lists multiple alternatives, each retrieved text is stored separately. The aho-corasick Apache alternative remains outstanding. The exact React 19.3.1 LICENSE was subsequently retrieved from the matching upstream release and mapped to the React, React DOM and Scheduler PURLs; the earlier failed lookup note is superseded. For cryptography, packaging and unicode-ident, each alternative/conjunctive license text is kept separate; no SPDX alternative has been selected by this evidence collection.

## 3. Per-component status

- `docs/dependencies/dependency-ledger.csv`: all 35 existing rows now have `upstream_text_status`, `upstream_text_path` and `upstream_text_url`. 13 rows have exact versioned license text stored; 22 are `not confirmed`.
- `docs/dependencies/sbom-notice-evidence.csv`: one row per each of the 777 SBOM PURLs. 166 component records map to exact versioned upstream text stored; the remaining 611 records are explicitly `not confirmed`.

The 35-row curated ledger and 777-row SBOM appendix are separate because their package coverage and validation rules differ. This does not claim complete license review.

## 4. What requires attribution or additional review

The SBOM SPDX metadata includes 234 Apache-2.0 records, 146 MIT records, 12 BSD-3-Clause records, 18 MPL-2.0 records, 18 Unicode-3.0 records, and additional license expressions including LGPL, EPL, CDDL, CDLA-Permissive, PSF, ISC, Zlib, Unlicense and Android SDK terms. These counts are SBOM component records, not deduplicated upstream projects.

- **Apache-2.0:** retain applicable copyright/license notices. A root NOTICE is not automatically required for every Apache-licensed component; inspect whether the upstream distribution has a NOTICE file and whether its attributions apply to the distributed work.
- **MIT / BSD-family:** retain the exact copyright and permission/disclaimer text required by the specific variant. BSD-3-Clause includes a non-endorsement condition.
- **MPL-2.0:** preserve the license and assess source-code/notice obligations for covered files and modifications.
- **LGPL / EPL / CDDL:** review exact version, combination/linking, source availability, notices and distribution form. Preserve OR and AND semantics; do not collapse expressions into a single license.
- **Unicode-3.0 / CDLA-Permissive / PSF and other terms:** collect their own exact upstream texts and attribution requirements.
- **Non-canonical metadata** such as `BSD style` and `Public Domain` remains unresolved until matched to exact upstream text.

## 5. Explicitly not confirmed

The following were not treated as verified license text:
- AndroidX and Maven POMs that only declare a license identifier.
- PyInstaller's documentation page, which is not a captured versioned copy of the complete GPL/Bootloader exception texts.
- pefile and pywin32-ctypes tested tag/path combinations that did not resolve.
- JUnit 4's tested versioned license path.
- Kotlin Compose compiler README, which points to a separate license file not captured here.
- ICU4X's unversioned current-branch LICENSE: it was not accepted as exact 2.4.0 evidence.
- dtoa-short's unversioned current-branch MPL text: it was not accepted as exact 0.3.5 evidence.
- JNA's short LICENSE overview: the full referenced LGPL/Apache license texts were not retrieved from the tested versioned paths.
- All other SBOM components without an exact version/revision-matched upstream text file.

## 6. NOTICE decision

**Do not create root NOTICE yet.** The collected files cover only a subset of the current inventory; the evidence appendix records each verified PURL separately and leaves all unresolved entries as `not confirmed`. The per-component evidence appendix deliberately says `not confirmed` where exact upstream text has not been retrieved. SPDX declarations and package metadata are not substitutes for the actual upstream license, copyright or NOTICE files.

The accurate current state is **notices pending**. A root or distribution-specific NOTICE can be prepared only after exact texts and actual distribution scope are reconciled. Apache-2.0 alone does not justify inventing a NOTICE.

## 7. Remaining work

1. Retrieve exact versioned LICENSE/COPYING/NOTICE and copyright files for all 777 PURLs, preserving separate license alternatives and conjunctive expressions.
2. Resolve the remaining SBOM component records currently marked `not confirmed`; the current evidence appendix now includes additional exact Python upstream texts, while all unresolved entries remain explicitly unconfirmed.
3. Determine actual shipped artifact contents and distinguish runtime, build-only, test-only and platform-specific packages.
4. Review MPL/LGPL/EPL/CDDL/Unicode/CDLA and non-canonical license metadata separately.
5. Only after the evidence is complete, prepare a minimal, source-faithful root or distribution-specific NOTICE where required.

No dependencies, lockfiles or code were changed. No REGISTERED/CANDIDATE status, P0/P1/P2 priority, provider choice, GAP_CODE, RRS, Voice, branch protection or `required-ci` setting was changed. No production-readiness claim is made.


## 8. Follow-up evidence batch

The branch evidence CSV was re-counted by unique PURL before this batch: 777 records, 22 marked verified (two equivalent verified-status spellings) and 755 `not confirmed`. This did not match the preceding conversational estimate of 23/754; the repository file is the source of truth. Thirteen additional exact versioned upstream texts have now been retrieved from release-tagged upstream repositories and recorded in the SBOM evidence CSV; current total: **111 verified PURLs and 666 `not confirmed`**. The matching curated dependency-ledger row for Starlette 1.10.0 was also updated. The MIT alternative for sniffio is preserved separately; its Apache-2.0 alternative remains outstanding. `pydantic-core` 2.50.5, `annotated-doc` 0.0.7 and `uvicorn` 0.55.0 remain `not confirmed` because a matching versioned source file could not be verified in this pass. No root NOTICE is created; status remains **notices pending**.


## 9. npm release evidence batch

Seven additional version-matched upstream LICENSE files were retrieved for csstype 3.2.4, detect-libc 2.1.2, postcss 8.5.35, nanoid 3.3.20, source-map-js 1.3.0, rolldown 1.3.4 and TypeScript 7.0.2. The exact release text paths and source URLs are recorded per affected PURL in the SBOM evidence appendix. The rolldown and TypeScript release texts are mapped only to their corresponding same-version platform packages from those releases. This batch updated 43 PURL rows; no license alternatives were collapsed.


## 10. Additional npm release evidence

Five further exact release-tagged LICENSE files were captured for React 19.3.1, @vitejs/plugin-react 6.3.1, fsevents 2.3.3, picomatch 4.0.7 and tinyglobby 0.2.17. The React text is mapped to the React, React DOM and Scheduler SBOM records from the corresponding release family. This batch updated 7 PURL rows. Tauri packages, React type declarations, picocolors and several other npm packages remain unresolved pending exact package/release source verification.


## 11. Lightning CSS platform packages

The exact `v1.33.0` upstream LICENSE from `parcel-bundler/lightningcss` is also recorded against the ten version-1.33.0 platform-specific npm packages. These are platform packages from the same release family, not separate upstream projects. This mapping updated 11 additional PURL rows; no license text was altered.


## 12. Reconciled current totals

Current branch appendix recount: **777 unique PURLs; 166 verified; 611 `not confirmed`**. Curated ledger: 35 rows, 13 with exact upstream text and 22 `not confirmed`. NOTICE remains **notices pending**.


## 13. Certifi evidence reconciliation

The exact `2026.11.20` upstream `LICENSE` was already present in `docs/licenses/upstream/` but its SBOM PURL row had not been linked. The source bytes were compared with `certifi/python-certifi` at the matching release ref and found byte-identical. The PURL `pkg:pypi/certifi@2026.11.20` is now linked to that path and source URL. Current appendix total: **97 verified; 680 `not confirmed`**.


## 14. fdir evidence

The exact `v6.5.0` upstream `LICENSE` from `thecodrr/fdir` was retrieved and stored as `docs/licenses/upstream/fdir-6.5.0-LICENSE.txt`. Its content was copied from the versioned raw source. The `pkg:npm/fdir@6.5.0` PURL now links to this text and source URL. Current appendix total: **98 verified; 679 `not confirmed`**.


## 15. picocolors evidence

The exact `v1.1.1` upstream `LICENSE` from `alexeyraspopov/picocolors` was retrieved and stored as `docs/licenses/upstream/picocolors-1.1.1-LICENSE.txt`. The matching `pkg:npm/picocolors@1.1.1` PURL now links to the versioned source. This is the ISC text for the package's stated license, not an MIT substitute. Current appendix total: **99 verified; 678 `not confirmed`**.


## 16. Tauri updater 2.13.3 dual-license evidence

The exact release tag `updater-js-v2.13.3` in `tauri-apps/plugins-workspace` provides separate `LICENSE_MIT` and `LICENSE_APACHE-2.0` texts for `@tauri-apps/plugin-updater`. Both upstream texts are preserved separately and linked to the matching `pkg:npm/%40tauri-apps/plugin-updater@2.13.3` PURL; the SPDX `OR` expression is not collapsed. Current appendix total: **111 verified PURLs and 666 `not confirmed`**.


## 17. Tauri 2.13.0 API and CLI packages

The exact tauri-v2.13.0 upstream release contains separate MIT and Apache-2.0 texts under packages/api/ and packages/cli/. Both alternatives are preserved separately. The API text is linked only to @tauri-apps/api@2.13.0; the CLI text is linked to @tauri-apps/cli@2.13.0 and its same-version platform-specific CLI packages. This batch mapped 13 PURLs (1 API, 12 CLI/platform). Current appendix total: 113 verified; 664 not confirmed.


## 18. Current count clarification

The 111/666 figure in the earlier draft was an arithmetic error: the SBOM CSV contains 88 rows with the singular verified label and 25 with the plural verified label, for **113 verified PURLs** total; the remaining **664** are `not confirmed`. The inventory remains 777 unique PURLs. Earlier section totals (96/681, 97/680, 98/679, 99/678 and 100/677) are historical snapshots recorded as evidence batches, not the current total.


## 19. Uvicorn evidence

The exact `0.55.0` upstream `LICENSE.md` from `Kludex/uvicorn` was retrieved and stored as `docs/licenses/upstream/uvicorn-0.55.0-LICENSE.txt`. The matching `pkg:pypi/uvicorn@0.55.0` PURL now links to the versioned source. Current appendix total: **114 verified; 663 `not confirmed`**.


## 20. annotated-doc evidence

The exact `0.0.7` upstream `LICENSE` from `fastapi/annotated-doc` was retrieved and stored as `docs/licenses/upstream/annotated-doc-0.0.7-LICENSE.txt`. The matching `pkg:pypi/annotated-doc@0.0.7` PURL now links to the versioned source. Current appendix total: **115 verified; 662 `not confirmed`**.


## 21. Cargo dual-license evidence

Exact version-tagged MIT and Apache-2.0 texts were retrieved separately for `autocfg` 1.5.2 (`cuviper/autocfg`), `arbitrary` 1.5.0 (`rust-fuzz/arbitrary`) and `getrandom` 0.2.17 (`rust-random/getrandom`). The corresponding three Cargo PURLs now point to both license alternatives; no OR expression was collapsed. Current appendix total: **118 verified; 659 `not confirmed`**.


## 22. Current evidence status

At this revision, the SBOM appendix contains **777 unique PURLs: 118 verified and 659 `not confirmed`**. The five most recent Cargo/Python evidence additions are documented in sections 19–21; earlier count snapshots are historical and should not be read as the current total.


## 23. Cargo workspace evidence batch

Exact release-tagged MIT and Apache-2.0 texts were retrieved for `cc` 1.14.0, `flate2` 1.1.11, `futures-rs` 0.3.34, `crossbeam-utils` 0.8.23 and `crossbeam-channel` 0.5.17. The futures release text is mapped to the same-release futures component family. This batch mapped 12 PURLs (4 individual crates plus 8 futures crates), retaining both license alternatives. Current appendix total: **130 verified; 647 not confirmed**.


## 24. Additional Cargo license variants

Exact release-matched upstream texts were retrieved for `bytes` 1.12.2 (MIT), `bytemuck` 1.25.2 (MIT, Apache-2.0 and Zlib), `byteorder` 1.5.1 (MIT and Unlicense) and `fastrand` 2.5.0 (MIT and Apache-2.0). Each expression's available alternatives are retained as separate source files; no alternative is silently chosen. Four PURLs were added to the verified set. Current appendix total: **134 verified; 643 `not confirmed`**.


## 25. GTK Rust workspace evidence

The exact release-tagged root MIT license files from `gtk-rs/gtk-rs-core` 0.22.11 and `gtk-rs/gtk3-rs` 0.19.0 were retrieved. They were mapped to the eleven and ten corresponding crates at those same release versions respectively (cairo/gdk-pixbuf/gio/glib/pango family and atk/gdk/gtk family). This batch mapped 21 PURLs. Current appendix total: **147 verified; 630 `not confirmed`**.


## 26. Additional GTK Rust crate mappings

Six more GTK core crates (`glib`, `glib-macros`, `glib-sys`, `gobject-sys`, `pango`, `pango-sys`) were mapped to the exact `gtk-rs-core` release text, and three GTK3 crates (`gtk`, `gtk-sys`, `gtk3-macros`) to the exact `gtk3-rs` release text. The source files were not duplicated; these are same-release components in the respective upstream workspaces. Nine additional PURLs are now verified. Current appendix total: **156 verified; 621 `not confirmed`**.


## 27. find-msvc-tools evidence

The exact `find-msvc-tools-v0.1.18` upstream release contains separate MIT and Apache-2.0 license texts under `find-msvc-tools/`. Both were preserved and linked to `pkg:cargo/find-msvc-tools@0.1.18`, retaining its dual-license expression. Current appendix total: **157 verified; 620 `not confirmed`**.


## 28. derive_more evidence

The exact `v2.1.1` upstream `LICENSE` from `JelteF/derive_more` was retrieved and preserved. It applies to the same-release `derive_more` and `derive_more-impl` Cargo packages, both declared MIT; both PURLs now link to the exact versioned text. Current appendix total: **159 verified; 618 `not confirmed`**.


## 29. Additional Cargo upstream texts

Exact release-tagged MIT and Apache-2.0 texts were retrieved for `concurrent-queue` 2.5.0, `dyn-clone` 1.0.20, `erased-serde` 0.4.11, `event-listener` 5.4.2 and `fdeflate` 0.3.7. Both alternatives are retained per crate. Five additional Cargo PURLs are verified. Current appendix total: **164 verified; 613 `not confirmed`**.


## 30. Additional Cargo license evidence

Exact MIT and Apache-2.0 texts were retrieved from the release tags for `event-listener-strategy` 0.5.4 and `bit-vec` 0.10.2. Both license alternatives are preserved separately and linked to their corresponding PURLs. Current appendix total: **166 verified; 611 `not confirmed`**.
