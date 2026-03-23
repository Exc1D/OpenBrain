# Troubleshooting Guide

> Common issues and how to fix them.

---

## Docker Issues

### Container won't start

**Symptom:** `docker start openbrain-pg` fails or container exits immediately.

```bash
# Check why container exited
docker logs openbrain-pg

# Common causes:
# - Port 5432 already in use
# - Volume permission issue
# - Docker daemon not running
```

**Fix:**
```bash
# Check if port is in use
ss -tlnp | grep 5432

# Check Docker is running
systemctl --user status docker  # if using rootless Docker
sudo systemctl status docker     # if using system Docker

# Try removing and recreating
docker stop openbrain-pg && docker rm openbrain-pg
docker run -d --name openbrain-pg --network host \
  -e POSTGRES_USER=openbrain \
  -e POSTGRES_PASSWORD=openbrain \
  -e POSTGRES_DB=openbrain \
  pgvector/pgvector:pg18
```

---

### PostgreSQL connection refused

**Symptom:** `connection to server at "localhost" (::1), port 5432 failed`

```bash
# Verify container is running
docker ps | grep openbrain-pg

# Verify port is listening
ss -tlnp | grep 5432

# Test from inside container
docker exec openbrain-pg psql -U openbrain -d openbrain -c "SELECT 1;"
```

**Fix:**
```bash
# Restart container
docker restart openbrain-pg
sleep 2

# Verify
ss -tlnp | grep 5432
```

---

### Authentication failed for `ob_reader` / `ob_writer`

**Symptom:** `FATAL: password authentication failed for user "ob_reader"`

The roles were created in the wrong database or without proper password.

```bash
# Check if roles exist
docker exec openbrain-pg psql -U openbrain -c "\du"

# If missing, recreate them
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

## Database Issues

### `relation "memories" does not exist`

**Symptom:** Database query fails because the table wasn't created.

```bash
# Check tables
docker exec openbrain-pg psql -U openbrain -d openbrain -c "\dt"

# Create table if missing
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

---

### pgvector extension not found

**Symptom:** `ERROR: extension "vector" does not exist`

```bash
# Enable extension
docker exec openbrain-pg psql -U openbrain -d openbrain -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

---

### Database exists in wrong database

**Symptom:** `memories` table exists but `ob_reader` role can't access it.

The roles were likely granted in the wrong database (e.g., `postgres` instead of `openbrain`).

```bash
# Verify current database
docker exec openbrain-pg psql -U openbrain -d openbrain -c "SELECT current_database();"

# Grant in correct database
docker exec openbrain-pg psql -U openbrain -d openbrain << 'EOF'
GRANT USAGE ON SCHEMA public TO ob_reader;
GRANT SELECT ON memories TO ob_reader;
GRANT USAGE ON SCHEMA public TO ob_writer;
GRANT SELECT, INSERT, UPDATE ON memories TO ob_writer;
EOF
```

---

## Python / Dependency Issues

### `No module named 'psycopg2'`

OpenBrain's dependencies are installed in the venv Python, not the system Python.

**Fix — use the venv Python:**
```bash
~/OpenBrain/.venv/bin/python -m open_brain.cli status
~/OpenBrain/.venv/bin/python -m open_brain.mcp_server
```

**Not:**
```bash
python3 -m open_brain.cli status   # Wrong Python
```

---

### `No module named 'sentence_transformers'`

The embedding package isn't installed, or was installed to the wrong environment.

```bash
# Install to venv
uv pip install sentence-transformers

# Verify
~/OpenBrain/.venv/bin/python -c "import sentence_transformers; print('ok')"
```

---

### `HF_TOKEN` warning on startup

**Symptom:** `Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN`

This is a warning, not an error. Semantic search still works — HuggingFace rate-limits anonymous requests.

**To silence it** (optional):
```bash
# Get a free token at https://huggingface.co/settings/tokens
export HF_TOKEN="hf_your_token_here"
```

---

## MCP Server Issues

### Claude Code doesn't see OpenBrain tools

The MCP server loads at Claude Code **startup**. If you created `~/.mcp.json` mid-session, you need to restart Claude Code.

```bash
# Verify ~/.mcp.json exists and is valid JSON
cat ~/.mcp.json | python3 -m json.tool > /dev/null && echo "valid JSON"

# Restart Claude Code:
# - Close the terminal and open a new one, OR
# - Run /new in the current session to start fresh
```

---

### MCP server starts but tools return errors

```bash
# Test MCP server directly
cat << 'EOF' | ~/OpenBrain/.venv/bin/python -m open_brain.mcp_server 2>/dev/null
{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
EOF
```

If this returns tool names, the server is working. Check the tool arguments.

---

### MCP server connection drops

The MCP server is stateless — each request opens a fresh DB connection. If you see intermittent failures:

```bash
# Check Docker container hasn't crashed
docker ps | grep openbrain-pg

# Check container logs
docker logs openbrain-pg --tail 20

# Restart container
docker restart openbrain-pg
```

---

## CLI Issues

### `ob-setup` hangs or errors

The setup wizard may have issues. Run the steps manually:

```bash
# 1. Create config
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

# 2. Run doctor
~/OpenBrain/.venv/bin/python -m open_brain.troubleshoot
```

---

### `capture` requires `--agent` and `--type`

This is expected behavior — the CLI requires explicit agent identity and memory type.

```bash
~/OpenBrain/.venv/bin/python -m open_brain.cli capture \
  --agent claude-code \
  --type session_summary \
  --area general \
  "Memory content here"
```

---

## Performance Issues

### Semantic search is slow

- Check the HNSW index exists: `\di idx_memories_embedding` in psql
- Ensure `ef_construction` is 64+ (default in our setup)
- For large datasets, consider increasing `m` parameter in HNSW index

### First search takes a long time

On cold start (after Docker restart), the embedding model may need to reload from cache. Subsequent searches are faster.

---

## Diagnostic Commands

```bash
# Full diagnostic
~/OpenBrain/.venv/bin/python -m open_brain.troubleshoot

# Container status
docker ps --format '{{.Names}}:{{.Status}}'

# Database connectivity
PGPASSWORD=openbrain psql -h localhost -U openbrain -d openbrain -c "SELECT 1;"

# Table and index check
docker exec openbrain-pg psql -U openbrain -d openbrain -c "\di idx_memories_embedding"

# Memory count
docker exec openbrain-pg psql -U openbrain -d openbrain -c "SELECT COUNT(*) FROM memories;"

# MCP server test
cat << 'EOF' | ~/OpenBrain/.venv/bin/python -m open_brain.mcp_server 2>/dev/null | python3 -c "import sys,json; r=json.load(sys.stdin); print('Tools:', [t['name'] for t in r.get('result',{}).get('tools',[])])"
{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
EOF
```
