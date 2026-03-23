# Deployment Guide — Arch Linux + Docker

> Complete setup for running OpenBrain on Arch Linux with Docker, integrated with Claude Code.

This guide covers the specific setup we've built: Arch Linux host, PostgreSQL + pgvector in Docker, Claude Code as the agent client.

---

## Prerequisites

| Requirement | Check |
|------------|-------|
| Docker | `docker --version` |
| Python 3.9+ | `python3 --version` |
| uv package manager | `uv --version` |
| Git | `git --version` |

---

## 1. Clone and Install OpenBrain

```bash
git clone https://github.com/jebus197/OpenBrain.git ~/OpenBrain
cd ~/OpenBrain
uv venv .venv
source .venv/bin/activate
uv pip install --no-build-isolation -e .
```

**Note:** The `-e .` editable install fails due to a `setuptools` compatibility issue. Install dependencies individually:

```bash
uv pip install psycopg2-binary sentence-transformers numpy mcp pgvector cryptography networkx
```

Then use the venv Python directly:
```bash
~/OpenBrain/.venv/bin/python -m open_brain.cli --help
~/OpenBrain/.venv/bin/python -m open_brain.mcp_server
```

---

## 2. Start PostgreSQL + pgvector

```bash
# Pull the image
docker pull pgvector/pgvector:pg18

# Run with host networking (binds to localhost:5432)
docker run -d --name openbrain-pg --network host \
  -e POSTGRES_USER=openbrain \
  -e POSTGRES_PASSWORD=openbrain \
  -e POSTGRES_DB=openbrain \
  pgvector/pgvector:pg18

# Set restart policy (auto-start on boot)
docker update --restart unless-stopped openbrain-pg
```

**Verify:**
```bash
PGPASSWORD=openbrain psql -h localhost -U openbrain -d openbrain -c "SELECT 1;"
# Expected: ?column? → 1
```

---

## 3. Initialize the Database

```bash
docker exec openbrain-pg psql -U openbrain -d openbrain -c "CREATE EXTENSION IF NOT EXISTS vector;"
docker exec openbrain-pg psql -U openbrain -d openbrain -c "CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";"
```

Create the `memories` table:

```bash
docker exec openbrain-pg psql -U openbrain -d openbrain << 'EOF'
CREATE TABLE IF NOT EXISTS memories (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    raw_text        TEXT NOT NULL,
    embedding       vector(384) NOT NULL,
    embedding_model TEXT NOT NULL DEFAULT 'BAAI/bge-small-en-v1.5',
    content_hash    TEXT,
    previous_hash   TEXT,
    signature       TEXT,
    metadata        JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
EOF
```

Create indexes:

```bash
docker exec openbrain-pg psql -U openbrain -d openbrain << 'EOF'
CREATE INDEX IF NOT EXISTS idx_memories_embedding
    ON memories USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS idx_memories_source_agent
    ON memories USING gin ((metadata -> 'source_agent'));
CREATE INDEX IF NOT EXISTS idx_memories_memory_type
    ON memories USING gin ((metadata -> 'memory_type'));
CREATE INDEX IF NOT EXISTS idx_memories_action_status
    ON memories USING gin ((metadata -> 'action_status'));
CREATE INDEX IF NOT EXISTS idx_memories_area
    ON memories USING gin ((metadata -> 'area'));
CREATE INDEX IF NOT EXISTS idx_memories_project
    ON memories USING gin ((metadata -> 'project'));
CREATE INDEX IF NOT EXISTS idx_memories_created_at
    ON memories (created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_memories_content_hash
    ON memories (content_hash) WHERE content_hash IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_memories_previous_hash
    ON memories (previous_hash) WHERE previous_hash IS NOT NULL;
EOF
```

Create roles:

```bash
docker exec openbrain-pg psql -U openbrain << 'EOF'
CREATE ROLE ob_reader WITH LOGIN PASSWORD 'ob_reader';
CREATE ROLE ob_writer WITH LOGIN PASSWORD 'ob_writer';
GRANT CONNECT ON DATABASE openbrain TO ob_reader, ob_writer;
GRANT USAGE ON SCHEMA public TO ob_reader;
GRANT SELECT ON memories TO ob_reader;
GRANT USAGE ON SCHEMA public TO ob_writer;
GRANT SELECT, INSERT, UPDATE ON memories TO ob_writer;
EOF
```

---

## 4. Configure OpenBrain

```bash
mkdir -p ~/.openbrain
cat > ~/.openbrain/config.json << 'EOF'
{
  "db_host": "localhost",
  "db_port": 5432,
  "db_name": "openbrain",
  "embedding_model": "BAAI/bge-small-en-v1.5",
  "embedding_dimension": 384,
  "token_budget": 2000,
  "areas": ["general", "backend", "frontend", "api"]
}
EOF
```

---

## 5. Configure Claude Code MCP

Create `~/.mcp.json`:

```json
{
  "mcpServers": {
    "open_brain": {
      "command": "/home/exxeed/OpenBrain/.venv/bin/python",
      "args": ["-m", "open_brain.mcp_server"],
      "env": {
        "OPEN_BRAIN_DB_HOST": "localhost",
        "OPEN_BRAIN_DB_PORT": "5432",
        "OPEN_BRAIN_DB_NAME": "openbrain",
        "OPEN_BRAIN_DB_USER": "ob_writer",
        "OPEN_BRAIN_DB_PASSWORD": "ob_writer"
      }
    }
  }
}
```

**Important:** Claude Code reads `~/.mcp.json` at startup. Start a **new** Claude Code session (or run `/new`) after creating this file.

---

## 6. Auto-Start Container on Login

Add a shell wrapper to `~/.bashrc` so the container starts automatically:

```bash
# ~/.bashrc — add at the end
claude() {
    docker start openbrain-pg 2>/dev/null
    command claude "$@"
}
```

After adding to `~/.bashrc`, **restart your terminal** or run `source ~/.bashrc`.

---

## 7. Verify Installation

```bash
# Check container is running
docker ps --format '{{.Names}}:{{.Status}}' | grep openbrain-pg

# Run diagnostics
~/OpenBrain/.venv/bin/python -m open_brain.troubleshoot

# Test CLI
~/OpenBrain/.venv/bin/python -m open_brain.cli status
~/OpenBrain/.venv/bin/python -m open_brain.cli list-recent

# Test capture
~/OpenBrain/.venv/bin/python -m open_brain.cli capture \
  --agent claude-code \
  --type session_summary \
  --area general \
  "OpenBrain installation verified"
```

Expected output from `troubleshoot`:
```
[PASS] Dependency: psycopg2-binary
[PASS] Dependency: sentence-transformers
[PASS] Dependency: mcp
[PASS] Dependency: pgvector
[PASS] Database 'openbrain'
[PASS] Schema: memories table
[PASS] Role: ob_reader
[PASS] Role: ob_writer
[PASS] Embedding model (384d)
```

---

## 8. Daily Usage

**Starting a session:**
```bash
# Open a new terminal — the claude() wrapper auto-starts the container
claude
```

**In Claude Code:**
```
/new   ← starts fresh session with MCP tools loaded
```

**Capture memory:**
```bash
~/OpenBrain/.venv/bin/python -m open_brain.cli capture \
  --agent claude-code \
  --type decision \
  --area backend \
  "Using PostgreSQL instead of SQLite for production"
```

**Search memory:**
```bash
~/OpenBrain/.venv/bin/python -m open_brain.cli search "database decisions"
~/OpenBrain/.venv/bin/python -m open_brain.cli list-recent --limit 5
```

**Get pending tasks:**
```bash
~/OpenBrain/.venv/bin/python -m open_brain.cli pending-tasks --project myproject
```

---

## Container Management

```bash
# Start
docker start openbrain-pg

# Stop (container will auto-restart on next login due to --restart unless-stopped)
docker stop openbrain-pg

# View logs
docker logs openbrain-pg

# Restart
docker restart openbrain-pg

# Destroy and recreate
docker stop openbrain-pg && docker rm openbrain-pg
# Then re-run the docker run command from step 2
```

---

## Updating OpenBrain

```bash
cd ~/OpenBrain
git pull
# Re-install if needed (dependencies may have changed)
uv pip install --no-build-isolation -e .
# Restart Claude Code to pick up MCP server changes
```

---

## File Locations

| File | Path |
|------|------|
| OpenBrain source | `~/OpenBrain/` |
| Python venv | `~/OpenBrain/.venv/` |
| Config | `~/.openbrain/config.json` |
| MCP config | `~/.mcp.json` |
| Docker container | `openbrain-pg` |
| Database (in container) | PostgreSQL 18 + pgvector |
| CLI wrapper | `~/OpenBrain/.venv/bin/python -m open_brain.cli` |
