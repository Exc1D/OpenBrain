# OpenBrain Architecture

> How OpenBrain works under the hood — from embedding to verification chain.

## System Overview

OpenBrain is a **persistent memory layer** for AI agents that survives across sessions, machines, and projects. It combines vector similarity search with cryptographic verification to provide memory that is both **findable** and **tamper-evident**.

```
┌─────────────────────────────────────────────────────────────────┐
│                        Claude Code / AI Agent                    │
│                                                                  │
│   Tools: capture_memory, semantic_search, list_recent,          │
│          get_pending_tasks, get_session_context, ...             │
└──────────────────────────────┬──────────────────────────────────┘
                               │  MCP (stdio + JSON-RPC)
┌──────────────────────────────▼──────────────────────────────────┐
│                      OpenBrain MCP Server                        │
│                    (open_brain.mcp_server)                       │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ capture_pipe │  │  embed_text  │  │   crypto (Ed25519)   │  │
│  │              │  │              │  │   hash chain, sigs   │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────────────────┘  │
│         │                 │                                      │
│  ┌──────▼─────────────────▼───────────────────────────────────┐   │
│  │                    Memory Facade                         │   │
│  │         (open_brain/api/memory_facade.py)               │   │
│  └──────────────────────────┬──────────────────────────────┘   │
└─────────────────────────────┼───────────────────────────────────┘
                              │
┌─────────────────────────────▼───────────────────────────────────┐
│                   PostgreSQL + pgvector                         │
│                     (Docker: openbrain-pg)                      │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                     memories table                        │   │
│  │  id | raw_text | embedding(384) | content_hash | ...   │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
│  Vector index (HNSW) ──── cosine distance ──── semantic search │
│  GIN indexes ────────────────────────────── metadata filtering   │
└──────────────────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Agent Interface | MCP (JSON-RPC over stdio) | Connect Claude Code and other agents |
| Python Runtime | Python 3.9+ | MCP server, CLI, crypto, embedding |
| Embedding | `sentence-transformers` + `BAAI/bge-small-en-v1.5` | 384-dim semantic vectors |
| Vector Store | pgvector (HNSW index) | Cosine similarity search |
| Database | PostgreSQL 14+ | Relational + vector hybrid storage |
| Crypto | `cryptography` (Ed25519, SHA-256) | Tamper-evident memory chain |
| Container | Docker + `--network host` | PostgreSQL + pgvector runtime |

## Data Flow

### Storing a Memory

```
Agent calls capture_memory(text="Working on auth feature")
    │
    ▼
MCP Server receives tool call
    │
    ▼
Generate content_hash = SHA-256(canonical(raw_text + metadata))
    │
    ├── Query previous_hash from last memory in chain
    │
    ▼
Generate signature = Ed25519.sign(content_hash + previous_hash, private_key)
    │
    ▼
Compute embedding = embed_text(raw_text) → 384-dim vector
    │
    ▼
Insert into PostgreSQL:
  memories(id, raw_text, embedding, embedding_model,
           content_hash, previous_hash, signature, metadata, created_at)
    │
    ▼
Return UUID to agent
```

### Retrieving Memories

**Semantic Search** — finds memories by meaning:
```
Agent calls semantic_search(query="what auth decisions were made")
    │
    ▼
Compute query_embedding = embed_text(query) → 384-dim vector
    │
    ▼
pgvector: SELECT * FROM memories
         ORDER BY embedding <=> query_embedding
         LIMIT 10
    │
    ▼
Return memories ranked by cosine distance
```

**Metadata Filtering** — finds by agent, type, area, project:
```
Agent calls list_recent(source_agent="claude-code", memory_type="decision")
    │
    ▼
PostgreSQL GIN index scan on metadata -> 'source_agent', 'memory_type'
    │
    ▼
Return filtered, time-sorted results
```

## The Verification Chain

OpenBrain implements a **5-layer integrity system** that makes memory tamper-evident:

```
Layer 1: Content Hash
  SHA-256(canonical(raw_text + metadata_json(sorted_keys)))
  └── Every memory has a deterministic fingerprint

Layer 2: Hash Chain
  previous_hash → points to the content_hash of the previous memory
  └── Chain is append-only; inserting a memory breaks the link

Layer 3: Digital Signature
  Ed25519 signature over (content_hash || previous_hash)
  └── Proves the memory was created by a keyholder

Layer 4: Merkle Epoch
  Periodic hash trees over a window of memories
  └── Enables efficient batch verification

Layer 5: Blockchain Anchor (optional)
  Record epoch hash on Ethereum / OTS / RFC3161
  └── External timestamped proof independent of OpenBrain
```

## Memory Types

| Type | Description | Use When |
|------|-------------|----------|
| `session_summary` | High-level recap of a session | End of working session |
| `decision` | A choice made with rationale | Architecture, approach, tool selection |
| `insight` | A learning or discovery | Found something useful |
| `task` | A work item with status | Tracking planned/in-progress/completed work |
| `blocker` | Something preventing progress | Stuck on dependency, waiting for input |
| `handoff` | Context transfer to another agent | Passing work to colleague or next session |
| `reasoning_checkpoint` | Intermediate reasoning state | Significant step in a complex problem |
| `review` | Code/file review note | Post-review observations |

## Database Schema

```sql
memories (
    id              UUID PRIMARY KEY,
    raw_text        TEXT NOT NULL,
    embedding       vector(384) NOT NULL,     -- pgvector
    embedding_model TEXT DEFAULT 'BAAI/bge-small-en-v1.5',
    content_hash    TEXT,                      -- SHA-256
    previous_hash   TEXT,                      -- Chain link
    signature       TEXT,                       -- Ed25519 hex
    metadata        JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
)

-- Indexes
USING hnsw (embedding vector_cosine_ops)       -- Semantic search
USING gin ((metadata -> 'source_agent'))       -- Filter by agent
USING gin ((metadata -> 'memory_type'))        -- Filter by type
USING gin ((metadata -> 'area'))                -- Filter by area
USING gin ((metadata -> 'project'))             -- Filter by project
```

## Key Paths

| Component | Path |
|-----------|------|
| MCP Server | `open_brain/mcp_server.py` |
| DB Layer | `open_brain/db.py` |
| Capture Pipeline | `open_brain/capture.py` |
| Crypto / Hashing | `open_brain/crypto.py` |
| Embedding | `open_brain/capture.py` (embed_text fn) |
| Reasoning Verification | `open_brain/reasoning.py` |
| Epoch System | `open_brain/epoch.py` |
| CLI | `open_brain/cli.py` |
| Facade | `open_brain/api/memory_facade.py` |
| Database Schema | `open_brain/setup_db.sql` |

## MCP Protocol

OpenBrain uses the **Model Context Protocol** over stdio:

```
initialize          →  Handshake, protocol version negotiation
tools/list          →  Enumerate all 10 available tools
tools/call          →  Invoke a tool with JSON arguments
```

All requests are JSON-RPC 2.0. The MCP server is stateless — each tool call opens a fresh DB connection.

## Configuration

Config lives in `~/.openbrain/config.json`:

```json
{
  "db_host": "localhost",
  "db_port": 5432,
  "db_name": "openbrain",
  "embedding_model": "BAAI/bge-small-en-v1.5",
  "embedding_dimension": 384,
  "token_budget": 2000,
  "areas": ["general", "backend", "frontend", "api"]
}
```

Environment variables override config fields (prefix `OPEN_BRAIN_`).
