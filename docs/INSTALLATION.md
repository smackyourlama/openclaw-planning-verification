# Installation Guide

## Requirements

- Python 3.12+
- SQLite (default) or PostgreSQL
- Ollama (optional, for local LLM) or OpenAI/Anthropic API key

## Quick Install

```bash
pip install openclaw-planning-verification
```

## With MCP Support

```bash
pip install 'openclaw-planning-verification[mcp]'
```

## Configuration

Create `.env` file:

```env
# Database (SQLite default)
OPV_DB_URL=sqlite+aiosqlite:///./data/opv.db

# LLM Provider
OPV_LLM_PROVIDER=ollama  # or openai, anthropic
OPV_LLM_MODEL=qwen3:8b-no-think
OPV_OLLAMA_URL=http://127.0.0.1:11434

# Or for OpenAI
# OPV_LLM_PROVIDER=openai
# OPV_OPENAI_API_KEY=sk-...
# OPV_LLM_MODEL=gpt-5-mini

# Behavior
OPV_MAX_RETRIES=3
OPV_QUALITY_THRESHOLD=8.5
OPV_VERIFY_CODE=true
OPV_LOG_LEVEL=INFO
```

## OpenClaw Integration

Add to gateway config (`openclaw.json`):

```json
{
  "plugins": {
    "entries": {
      "openclaw-planning-verification": {
        "kind": "mcp",
        "command": "/path/to/.venv/bin/opv-mcp",
        "env": {
          "OPV_DB_URL": "sqlite+aiosqlite:///./data/opv.db",
          "OPV_LLM_PROVIDER": "ollama",
          "OPV_OLLAMA_URL": "http://127.0.0.1:11434"
        }
      }
    }
  }
}
```

Then restart gateway.

## Docker

```bash
docker build -t openclaw-pv .
docker run -p 8000:8000 \
  -e OPV_DB_URL=sqlite+aiosqlite:///data/opv.db \
  -e OPV_LLM_PROVIDER=ollama \
  -e OPV_OLLAMA_URL=http://host.docker.internal:11434 \
  -v ./data:/app/data \
  openclaw-pv
```

## Verify Installation

```bash
opv --help
opv status
```

## Troubleshooting

### Database locked
Ensure only one process uses SQLite file. Use PostgreSQL for multi-process.

### LLM connection failed
Check `OPV_OLLAMA_URL` or API keys. Test with `curl http://127.0.0.1:11434/api/tags`.

### MCP tools not appearing
Verify gateway logs show plugin loaded. Check `opv-mcp` runs manually.