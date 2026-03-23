# OpenBrain Workflows

> When and how to use each memory type and tool for effective context continuity.

---

## Session Start

**Goal:** Resume where you left off with full context.

```bash
# 1. Claude Code auto-connects via ~/.mcp.json
# 2. Use get_session_context at the start of each session:

claude-code$ get_session_context(agent="claude-code", project="myapp")
# Returns: pending_tasks, blocked_tasks, last_summary, last_reasoning
```

**What to do with the context:**
- Review `pending_tasks` — pick up where you left off
- Check `blocked_tasks` — see if blockers are resolved
- Read `last_summary` — refresh on what you were doing
- Check `last_reasoning` — restore complex problem state

---

## Session End

**Goal:** Capture everything for the next session.

```bash
claude-code$ capture_memory(
  text="Session recap: completed user auth, found issue in payment module — deferred to next session. Decisions: JWT RS256, bcrypt for passwords. Blockers: waiting on API spec from backend team.",
  source_agent="claude-code",
  memory_type="session_summary",
  area="backend",
  project="myapp"
)
```

**Also capture important individual memories during the session:**
- Decisions: `capture_memory(..., memory_type="decision")`
- Insights: `capture_memory(..., memory_type="insight")`
- Tasks: `capture_memory(..., memory_type="task", action_status="pending")`

---

## Making a Decision

```bash
capture_memory(
  text="Decision: using React Query for server state, not Redux. Rationale: React Query is simpler for our data-fetching patterns, has better caching out of the box, and the team has prior experience with it. Redux would add boilerplate without benefit here.",
  source_agent="claude-code",
  memory_type="decision",
  area="frontend",
  project="myapp"
)
```

**Template:**
```
Decision: [what]
Rationale: [why option X over Y]
Considered alternatives: [what else was weighed]
```

---

## Creating Tasks

```bash
# Create a pending task
capture_memory(
  text="Implement user profile page with avatar upload",
  source_agent="claude-code",
  memory_type="task",
  action_status="pending",
  priority="medium",
  project="myapp"
)

# When completed, update it
update_task_status(
  memory_id="<UUID>",
  new_status="completed",
  agent="claude-code",
  note="Avatar upload working, including crop and resize"
)
```

---

## Capturing Reasoning

For complex problems, capture checkpoints so reasoning can be restored:

```bash
# At a significant step in complex reasoning
capture_memory(
  text="Reasoning checkpoint: Approach A (recursive) rejected — O(n²) on deep trees. Switched to Approach B (iterative with stack) — O(n). Stack frames show 3 nested levels in worst case, acceptable.",
  source_agent="claude-code",
  memory_type="reasoning_checkpoint",
  area="backend"
)
```

---

## Handoffs

When passing work to another agent or next session:

```bash
capture_memory(
  text="Handoff: Payment module. Status: 80% complete. Remaining: webhook endpoint + retry logic. Key decision: using idempotency keys for payment deduplication (see decision UUID). Next step: implement PaymentProcessor.retry() at line 87 of payment.py.",
  source_agent="claude-code",
  memory_type="handoff",
  area="backend",
  project="myapp"
)
```

---

## Semantic Search Examples

```bash
# Find past decisions about authentication
semantic_search(
  query="authentication approach decisions",
  project="myapp"
)

# Find all session summaries mentioning a specific feature
semantic_search(
  query="what was discussed about the notification system",
  memory_type="session_summary"
)

# Find insights related to database
semantic_search(
  query="database schema insights and learnings",
  area="backend"
)
```

---

## Verification Workflow

```bash
# Verify a specific memory is intact
assemble_proof(memory_id="<UUID>")
# Returns: content_hash, signature, verification steps

# Verify an entire reasoning chain
verify_reasoning_chain(agent="claude-code", session_id="<session-ID>")
# Returns: valid=true/false, failed_at layer if broken
```

Use verification when:
- Auditing memory integrity
- Before major architectural decisions
- After any suspected tampering or data corruption
