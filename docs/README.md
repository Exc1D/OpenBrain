# OpenBrain Documentation

> Persistent memory for AI agents — find what you decided, why, and what came before.

```
docs/
├── README.md           ← This file
├── ARCHITECTURE.md     ← How OpenBrain works internally
├── MCP-TOOLS.md        ← All 10 MCP tool references
├── DEPLOYMENT.md       ← Arch Linux + Docker installation
├── TROUBLESHOOTING.md  ← Common issues and fixes
└── WORKFLOWS.md        ← When to use each tool and memory type
```

## Quick Start

```bash
# Already installed? Just start Claude Code.
claude  # container auto-starts via bash wrapper

# In a new session:
/new    # fresh session with MCP tools loaded

# Capture your first memory:
capture_memory(
  text="OpenBrain is now connected",
  source_agent="claude-code",
  memory_type="session_summary"
)
```

## Core Concepts

| Concept | Description |
|---------|-------------|
| **Semantic Search** | Find memories by meaning, not keywords |
| **Hash Chain** | Append-only chain of SHA-256 hashes — inserting a memory breaks the chain |
| **Ed25519 Signatures** | Cryptographic proof of authorship |
| **MCP Protocol** | How Claude Code communicates with OpenBrain |
| **pgvector** | PostgreSQL extension for vector similarity search |

## Memory Types

| Type | Use |
|------|-----|
| `session_summary` | End-of-session recap |
| `decision` | Architectural/design choices |
| `task` | Work items with status tracking |
| `insight` | Learnings and discoveries |
| `blocker` | Obstacles and dependencies |
| `handoff` | Context passing between agents |
| `reasoning_checkpoint` | Complex problem solving state |
| `review` | Code review notes |

## Key Tools

| Tool | Purpose |
|------|---------|
| `capture_memory` | Store anything worth remembering |
| `semantic_search` | Find memories by meaning |
| `get_session_context` | Restore full context at session start |
| `list_recent` | See recent memories |
| `get_pending_tasks` | Find open work items |
| `update_task_status` | Mark tasks complete |
| `verify_reasoning_chain` | Check memory integrity |

## Architecture

```
Claude Code → MCP (stdio) → open_brain.mcp_server → PostgreSQL + pgvector
                                     ↓
                            embed_text() → BAAI/bge-small-en-v1.5
                                     ↓
                              memories table
                              (vector + hash chain)
```
