# 03. Memory & Knowledge

**Status: draft; storage and retrieval design not approved.** Handles personal memory, knowledge ingestion, retrieval, graph relationships and synchronization.

## Packages
03.01 Personal memory — short/long term, user-controlled retention/deletion, provenance.
03.02 Knowledge base — ingestion, parsing, indexing, permission-aware search.
03.03 RAG — chunking, embeddings, retrieval/reranking, citations/source validation.
03.04 Knowledge graph — entities, relations, graph queries and temporal history.
03.05 Synchronization — device sync, conflict resolution, export/import and recovery.

## Candidate research
[Mem0](https://github.com/mem0ai/mem0), [Qdrant](https://github.com/qdrant/qdrant), [Milvus](https://github.com/milvus-io/milvus), [pgvector](https://github.com/pgvector/pgvector), [LlamaIndex](https://github.com/run-llama/llama_index), [RAGFlow](https://github.com/infiniflow/ragflow).

Audit privacy, deletion guarantees, provenance, retrieval quality, data portability, resource use and license.


## Ownership boundary with WS07 and WS08

WS03 owns the meaning and lifecycle of memory/knowledge: classification, provenance, indexing/retrieval, retention, deletion and export semantics. WS03 does not implement pairing, transport delivery, sync cursors or conflict-resolution protocol (WS07), and does not own backup manifests, retention of backup sets, integrity checks or restore (WS08). A memory export request is a domain operation; the backup subsystem performs the backup mechanics.
