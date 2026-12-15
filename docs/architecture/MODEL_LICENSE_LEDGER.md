# Model Weights and Runtime License Ledger

**Status:** v0.1 model baseline selected; exact upstream revisions and serving quantizations pinned below. This is a technical provenance ledger, not legal advice.



## Owner distribution decision — 2026-12-15

**Owner decision:** all Qwen model weights and quantized derivatives are approved for **internal evaluation and inference only**. Distribution, bundling, publishing, mirroring, or redistribution of model weights is **not approved**. This restriction applies regardless of the upstream model-card license and regardless of whether an immutable source revision or file hash is recorded. Runtime binaries and model weights remain separate license/provenance items. Preserve upstream LICENSE/NOTICE and attribution for internal copies; do not infer permission to distribute weights from Apache-2.0 metadata. Any future distribution requires a separate explicit owner decision and artifact-specific review.

## v0.1 selected models

The listed Qwen2.5 model cards display Apache License 2.0 and the upstream repositories include LICENSE files. Keep LICENSE/NOTICE with every distributed model package, preserve copyright/patent/attribution notices, mark modified files, and do not treat Apache 2.0 as a trademark grant.

| Role | Exact upstream artifact | Immutable revision | Runtime / quantization | Deployment pin |
|---|---|---|---|---|
| Server general | Qwen/Qwen2.5-14B-Instruct | cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8 | Ollama qwen2.5:14b-instruct-q4_K_M; Q4_K_M | Ollama display prefix 7cdf5a0187d5; full manifest SHA-256 not yet captured — deployment blocked |
| Coding bot primary | Qwen/Qwen2.5-Coder-14B-Instruct | aedcc2d42b622764e023cf882b6652e646b95671 | Ollama qwen2.5-coder:14b; Q4_K_M | Ollama display prefix 9ec8897f747e; full manifest SHA-256 not yet captured — deployment blocked |
| Coding bot lower resource | Qwen/Qwen2.5-Coder-7B-Instruct | c03e6d358207e414f1eca0bb1891e29f1db0e242 | Ollama qwen2.5-coder:7b-instruct; Q4_K_M | Ollama display prefix dae161e27b0e; full manifest SHA-256 not yet captured — deployment blocked |
| Android local | Qwen/Qwen2.5-1.5B-Instruct-GGUF | 91cad51170dc346986eccefdc2dd33a9da36ead9 | qwen2.5-1.5b-instruct-q4_k_m.gguf; GGUF Q4_K_M; 1.12 GB | SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`; verified against the Xet pointer for the exact pinned file revision and recorded in [Android model manifest](../../apps/android/app/src/main/assets/model-manifest.json) |

### Official provenance

- [Qwen2.5-14B-Instruct model card](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct/tree/cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8) and [LICENSE](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct/blob/cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8/LICENSE).
- [Qwen2.5-Coder-14B-Instruct model card](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct/tree/aedcc2d42b622764e023cf882b6652e646b95671) and [LICENSE](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct/blob/aedcc2d42b622764e023cf882b6652e646b95671/LICENSE).
- [Qwen2.5-Coder-7B-Instruct model card](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/tree/c03e6d358207e414f1eca0bb1891e29f1db0e242) and [LICENSE](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/blob/c03e6d358207e414f1eca0bb1891e29f1db0e242/LICENSE).
- [Qwen2.5-1.5B-Instruct-GGUF model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9) and [Q4_K_M artifact](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf).
- [Ollama Qwen2.5 14B Q4_K_M](https://ollama.com/library/qwen2.5:14b-instruct-q4_K_M): digest prefix 7cdf5a0187d5, approximately 9 GB.
- [Ollama Qwen2.5-Coder 14B](https://ollama.com/library/qwen2.5-coder:14b): digest prefix 9ec8897f747e, approximately 9 GB.
- [Ollama Qwen2.5-Coder tags](https://ollama.com/library/qwen2.5-coder:7b-instruct): 7B Q4_K_M digest prefix dae161e27b0e, approximately 4.7 GB.

## Per-artifact license decision

The pinned Qwen artifacts below have technical license evidence recorded at their immutable upstream revisions. The model cards identify Apache License 2.0 and the corresponding upstream repositories expose a `LICENSE` file at the same revision. Apache 2.0 permits commercial use and redistribution subject to its conditions; it does not grant trademark rights. This records the upstream license evidence, **not** an owner decision to redistribute weights.

| Artifact | Immutable source revision | License evidence | Project use decision | Release decision |
|---|---|---|---|---|
| Qwen2.5-14B-Instruct | `cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8` | Apache-2.0 model card and pinned `LICENSE` | Internal evaluation/inference only; preserve Apache notices | No bundled or redistributed weights until full Ollama manifest digest and release review |
| Qwen2.5-Coder-14B-Instruct | `aedcc2d42b622764e023cf882b6652e646b95671` | Apache-2.0 model card and pinned `LICENSE` | Internal evaluation/inference only; preserve Apache notices | No bundled or redistributed weights until full Ollama manifest digest and release review |
| Qwen2.5-Coder-7B-Instruct | `c03e6d358207e414f1eca0bb1891e29f1db0e242` | Apache-2.0 model card and pinned `LICENSE` | Internal evaluation/inference only; preserve Apache notices | No bundled or redistributed weights until full Ollama manifest digest and release review |
| Qwen2.5-1.5B-Instruct-GGUF | `91cad51170dc346986eccefdc2dd33a9da36ead9` | Pinned upstream model card; GGUF artifact SHA-256 recorded above | Internal on-device evaluation only; preserve Apache notices | No redistribution until final package notice/provenance review |

The short Ollama identifiers in the deployment-pin column are display prefixes, not cryptographic integrity pins. The Android GGUF's full SHA-256 matches the upstream Xet pointer at the pinned revision; this verifies the expected file identity, but does not itself grant redistribution approval. A model may be used for internal evaluation only while its release/deployment pin remains blocked.

## Server upgrade target

Qwen/Qwen2.5-32B-Instruct is Apache-2.0 in its model metadata. Candidate Ollama tag qwen2.5:32b-instruct-q4_K_M has digest prefix 9f13ba1299af and is approximately 20 GB. It is not the v0.1 default. Upgrade only after quality, memory/VRAM, throughput, latency, concurrency and cost benchmarks pass. See [model card](https://huggingface.co/Qwen/Qwen2.5-32B-Instruct) and [Ollama tag](https://ollama.com/library/qwen2.5:32b-instruct-q4_K_M).

## Explicitly not approved

| Family | Decision | Reason |
|---|---|---|
| Meta Llama | Not selected; not approved for v0.x distribution | Exact-release legal and license review required |
| Google Gemma | Not selected; not approved for v0.x distribution | Exact-release terms and legal review required |
| Other families | Not selected | Exact artifact, immutable revision, license evidence and owner ADR required |

## Conditions

- Runtime code, weights, tokenizer, chat template, configuration, adapters/LoRA, quantized derivatives and safety assets are separate provenance/license items.
- Quantization does not remove upstream obligations. Record source revision, converter/runtime version, quantization parameters and SHA-256 for every produced file.
- Do not use mutable main/latest or unpinned Ollama tags in release builds.
- Preserve LICENSE/NOTICE, attribution and modification notices when redistributing.
- Apache 2.0 does not grant permission to use licensor trademarks.
- Do not infer any additional acceptable-use grant beyond the actual license and attached terms.
- No Llama/Gemma weights, adapters or quantized derivatives may be bundled until their exact-artifact review is recorded.

Re-review on model, manifest, tokenizer/template, conversion, distribution-channel or commercial-use changes. The public Ollama tag pages expose only 12-character display prefixes; these are not full integrity pins. **Deployment is blocked** until the exact 64-character manifest digest is captured from each immutable registry tag (for example, hash the raw OCI manifest returned for the exact tag) and compared with the deployment manifest. Never promote a prefix to a full digest by guessing. The Android GGUF already has a full SHA-256.