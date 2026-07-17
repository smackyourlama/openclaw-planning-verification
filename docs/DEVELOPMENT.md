# Development Guide

## Setup

```bash
git clone https://github.com/your-org/openclaw-planning-verification
cd openclaw-planning-verification
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev,mcp]
pre-commit install
```

## Project Structure

```
openclaw-planning-verification/
├── src/openclaw_pv/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── models.py
│   │   ├── database.py
│   │   ├── logging.py
│   │   └── exceptions.py
│   ├── planner/
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   ├── prompts.py
│   │   └── schemas.py
│   ├── decomposer/
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   └── graph.py
│   ├── executor/
│   │   ├── __init__.py
│   │   ├── manager.py
│   │   ├── runners/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── code.py
│   │   │   ├── research.py
│   │   │   ├── documentation.py
│   │   │   └── analysis.py
│   │   └── state.py
│   ├── verifier/
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   ├── checks/
│   │   │   ├── __init__.py
│   │   │   ├── requirement.py
│   │   │   ├── logic.py
│   │   │   ├── consistency.py
│   │   │   ├── completeness.py
│   │   │   ├── safety.py
│   │   │   ├── code.py
│   │   │   ├── research.py
│   │   │   └── documentation.py
│   │   └── schemas.py
│   ├── corrector/
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   ├── strategies/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── code_fix.py
│   │   │   ├── content_rewrite.py
│   │   │   └── logic_repair.py
│   │   └── schemas.py
│   ├── scoring/
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   ├── dimensions.py
│   │   └── schemas.py
│   ├── progress/
│   │   ├── __init__.py
│   │   ├── tracker.py
│   │   └── display.py
│   ├── audit/
│   │   ├── __init__.py
│   │   ├── logger.py
│   │   └── schemas.py
│   ├── reflection/
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   └── schemas.py
│   ├── mcp/
│   │   ├── __init__.py
│   │   └── server.py
│   └── cli/
│       ├── __init__.py
│       └── main.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_planner.py
│   ├── test_decomposer.py
│   ├── test_executor.py
│   ├── test_verifier.py
│   ├── test_corrector.py
│   ├── test_scoring.py
│   ├── test_audit.py
│   └── test_integration.py
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DEVELOPMENT.md
│   ├── INSTALLATION.md
│   └── API_REFERENCE.md
├── pyproject.toml
├── README.md
├── LICENSE
└── .github/workflows/ci.yml
```

## Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=openclaw_pv --cov-report=html

# Specific test file
pytest tests/test_planner.py -v

# Integration tests only
pytest tests/test_integration.py -v
```

## Code Style

```bash
# Format
ruff format .

# Lint
ruff check .

# Type check
mypy src/openclaw_pv
```

## Adding New Components

### New Verifier Check

1. Create `src/openclaw_pv/verifier/checks/my_check.py`
2. Implement `VerificationCheck` protocol
3. Register in `src/openclaw_pv/verifier/checks/__init__.py`

### New Correction Strategy

1. Create `src/openclaw_pv/corrector/strategies/my_strategy.py`
2. Implement `CorrectionStrategy` protocol
3. Register in `src/openclaw_pv/corrector/strategies/__init__.py`

### New Task Runner

1. Create `src/openclaw_pv/executor/runners/my_runner.py`
2. Implement `TaskRunner` abstract base class
3. Register in `src/openclaw_pv/executor/runners/__init__.py`

## Database Migrations

```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head
```

## Debugging

Enable debug logging:
```bash
export OPV_LOG_LEVEL=DEBUG
```

## Release Process

1. Update version in `pyproject.toml`
2. Update `CHANGELOG.md`
3. Create tag: `git tag v0.x.x`
4. Push: `git push origin --tags`
5. GitHub Actions builds and publishes to PyPI