# 02. AI Engines

**Status: draft; no runtime/provider selected.** Abstracts model execution, provider connectivity, routing and compute capabilities.

## Packages
02.01 Local models — runtime, model storage, resource management, low-resource optimization.
02.02 Cloud models — provider adapters, credential handling, switching, quota/error handling.
02.03 Routing — task-based selection, fallback, load balancing, cost/privacy policy.
02.04 Compatibility — normalized requests/responses, streaming and tool-call compatibility.
02.05 Compute — CPU, GPU/accelerators, distributed inference, capability detection.

## Candidate research
[Ollama](https://github.com/ollama/ollama), [llama.cpp](https://github.com/ggml-org/llama.cpp), [vLLM](https://github.com/vllm-project/vllm), [LocalAI](https://github.com/mudler/LocalAI), [LiteLLM](https://github.com/BerriAI/litellm).

Measure supported hardware, model formats, latency, memory, offline behavior, API compatibility, license and operational complexity.
