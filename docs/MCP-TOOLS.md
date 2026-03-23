# OpenBrain MCP Tools Reference

> Complete reference for all 10 OpenBrain MCP tools available to Claude Code.

All tools accept JSON arguments via the MCP protocol. In Claude Code, they appear as native tools once the `~/.mcp.json` server is connected.

---

## `capture_memory`

Store a memory in the shared brain.

**Arguments:**
```json
{
  "text": "string",          // Required. The memory content
  "source_agent": "string",   // Required. Agent ID (e.g. 'claude-code', 'cc')
  "memory_type": "string",    // Required. One of: blocker, decision, handoff,
                              //           insight, reasoning_checkpoint,
                              //           review, session_summary, task
  "area": "string",           // Optional. api|backend|frontend|general
  "action_status": "string",  // Optional. Required for memory_type=task.
                              //           blocked|cancelled|completed|
                              //           in_progress|pending
  "assigned_to": "string",    // Optional. Agent to assign task to
  "priority": "string",       // Optional. low|medium|high|critical
  "project": "string"         // Optional. Project scope (e.g. 'myproject')
}
```

**Returns:** UUID string (e.g. `"a01498c5-9e8e-4081-8146-1caac267226d"`)

**Example:**
```json
{
  "text": "Decision: use JWT RS256 for auth tokens, not HS256. HS256 is symmetric — if any service is compromised, all tokens are forged. RS256 is asymmetric.",
  "source_agent": "claude-code",
  "memory_type": "decision",
  "area": "backend",
  "project": "myapp"
}
```

---

## `semantic_search`

Search memories by meaning, not keywords.

**Arguments:**
```json
{
  "query": "string",         // Required. Natural language query
  "limit": 10,               // Optional. Max 20, default 10
  "source_agent": "string",  // Optional. Filter by agent
  "memory_type": "string",    // Optional. Filter by type
  "area": "string",           // Optional. Filter by area
  "project": "string"         // Optional. Filter by project
}
```

**Returns:** Array of memories ranked by semantic similarity (cosine distance). Distance `0.0` = exact match, lower is better.

**Example:**
```json
{
  "query": "what authentication approach did we decide on",
  "project": "myapp"
}
```

**Response:**
```json
{
  "id": "...",
  "raw_text": "Decision: use JWT RS256 for auth tokens...",
  "metadata": {"source_agent": "claude-code", "memory_type": "decision"},
  "created_at": "2026-03-22T14:00:00+00:00",
  "distance": 0.182
}
```

---

## `list_recent`

List recent memories, newest first.

**Arguments:**
```json
{
  "limit": 20,               // Optional. Max 50, default 20
  "source_agent": "string",  // Optional. Filter by agent
  "memory_type": "string",   // Optional. Filter by type
  "area": "string",           // Optional. Filter by area
  "project": "string"         // Optional. Filter by project
}
```

**Returns:** Array of memories ordered by `created_at DESC`.

**Example:**
```json
{
  "limit": 5,
  "memory_type": "session_summary"
}
```

---

## `get_pending_tasks`

Get pending and blocked tasks.

**Arguments:**
```json
{
  "assigned_to": "string",   // Optional. Agent ID. Returns tasks assigned
                              //           to this agent + tasks assigned to 'all'
  "project": "string"         // Optional. Filter by project
}
```

**Returns:** Tasks with `action_status` of `pending` or `blocked`.

**Example:**
```json
{
  "assigned_to": "claude-code",
  "project": "myapp"
}
```

---

## `update_task_status`

Update a task's status (e.g. mark it complete).

**Arguments:**
```json
{
  "memory_id": "string",     // Required. UUID of the task memory
  "new_status": "string",    // Required. blocked|cancelled|completed|
                              //           in_progress|pending
  "agent": "string",          // Required. Agent performing the update
  "note": "string"            // Optional. Note about the update
}
```

**Returns:** Updated memory object.

**Example:**
```json
{
  "memory_id": "a01498c5-9e8e-4081-8146-1caac267226d",
  "new_status": "completed",
  "agent": "claude-code",
  "note": "Finished after reviewing PR #42"
}
```

---

## `get_session_context`

Get composite startup context for an agent — pending tasks, blocked tasks, recent activity from other agents, and the agent's last session summary.

**Arguments:**
```json
{
  "agent": "string",          // Required. Agent identifier
  "project": "string"         // Optional. Project scope
}
```

**Returns:** Composite object with:
- `pending_tasks`: array of pending task memories
- `blocked_tasks`: array of blocked task memories
- `recent_activity`: memories from other agents since last session
- `last_summary`: most recent session_summary for this agent
- `last_reasoning`: most recent reasoning_checkpoint for this agent

**Example:**
```json
{
  "agent": "claude-code",
  "project": "myapp"
}
```

---

## `assemble_proof`

Assemble a self-contained cryptographic proof package for a memory. Verifiable with SHA-256 + Ed25519 — no OpenBrain installation required.

**Arguments:**
```json
{
  "memory_id": "string"       // Required. UUID of the memory to prove
}
```

**Returns:** Object containing:
- `memory`: the full memory
- `content_hash`: SHA-256 of canonical memory
- `previous_hash`: hash of preceding memory in chain
- `signature`: Ed25519 signature over (content_hash || previous_hash)
- `public_key`: the Ed25519 public key that created the signature
- `verification_instructions`: steps to verify manually

---

## `get_reasoning_chain`

Retrieve chronological reasoning checkpoints for an agent.

**Arguments:**
```json
{
  "agent": "string",          // Required. Source agent identifier
  "session_id": "string",     // Optional. Filter to specific session
  "limit": 20                  // Optional. Max 1000, default 20
}
```

**Returns:** Array of memories with `memory_type: reasoning_checkpoint`, ordered chronologically.

---

## `verify_reasoning_chain`

Verify a reasoning checkpoint chain with 5 checks:

1. **Content hash integrity** — SHA-256 matches stored content_hash
2. **Hash chain continuity** — each memory's previous_hash matches prior memory
3. **Signature validity** — Ed25519 signature is cryptographically valid
4. **Epoch inclusion** — memory is in a sealed Merkle epoch
5. **Epoch chain** — epoch hashes form a continuous chain

**Arguments:**
```json
{
  "agent": "string",          // Required. Source agent identifier
  "session_id": "string"       // Optional. Filter to specific session
}
```

**Returns:** Object with:
- `valid`: boolean
- `checks`: array of per-layer results with details on any failures
- `failed_at`: which layer failed, if any

---

## `record_anchor`

Record blockchain anchor metadata for a sealed epoch.

**Arguments:**
```json
{
  "epoch_id": "string",         // Required. UUID of the sealed epoch
  "anchored_at": "string",     // Required. ISO 8601 timestamp
  "anchor_metadata": {          // Required. Chain-specific metadata
    "proof_type": "string",   // ethereum | ots | rfc3161
    // ... additional fields vary by proof_type
  }
}
```

**Returns:** Confirmation with anchor record details.

---

## Quick Reference: memory_type → When to Use

| memory_type | When to call capture_memory |
|-------------|------------------------------|
| `session_summary` | End of each Claude Code session |
| `decision` | When making an architectural or design choice |
| `insight` | When discovering something useful |
| `task` | When creating a work item (with `action_status`) |
| `blocker` | When hitting an obstacle |
| `handoff` | When passing context to another agent/session |
| `reasoning_checkpoint` | At significant steps in complex reasoning |
| `review` | After code review or PR review |

## Quick Reference: Tool → Use Case

| Need | Tool |
|------|------|
| Remember something for later | `capture_memory` |
| Find what was decided about X | `semantic_search` |
| See what I worked on recently | `list_recent` |
| Get startup context | `get_session_context` |
| Find open tasks | `get_pending_tasks` |
| Mark task done | `update_task_status` |
| Verify memory wasn't tampered with | `assemble_proof` |
| Verify reasoning chain integrity | `verify_reasoning_chain` |
| Record blockchain proof | `record_anchor` |
