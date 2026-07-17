# OpenClaw Planning + Verification System

[![PyPI](https://img.shields.io/pypi/v/openclaw-planning-verification)](https://pypi.org/project/openclaw-planning-verification/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)

A production-ready Planning + Verification System for OpenClaw that transforms direct-response agents into structured task execution systems that plan, execute, verify, and self-correct.

## Features

- **Planner Engine** - Analyzes requests, determines objectives, constraints, dependencies, risks, and success criteria
- **Task Decomposer** - Breaks large tasks into independently executable subtasks with clear completion criteria
- **Execution Manager** - Runs tasks in order, tracks status, handles retries, records outputs
- **Verification Engine** - Reviews outputs against requirements, logic, consistency, completeness, and safety
- **Correction Engine** - Automatically fixes failures and re-verifies (configurable retries, default 3)
- **Quality Scoring Engine** - Scores accuracy, completeness, maintainability, security, performance
- **Progress Tracker** - Real-time progress display for users
- **Audit Logger** - Complete audit trail of requests, plans, executions, corrections, outcomes

## Installation

```bash
pip install openclaw-planning-verification
```

Or with MCP support:

```bash
pip install 'openclaw-planning-verification[mcp]'
```

## Quick Start

```python
from openclaw_pv import PlanningSystem

pv = PlanningSystem()

# Create and execute a plan
result = await pv.execute("Build a REST API with authentication")
```

## OpenClaw Integration

Available as native tools:

```python
planning.create_plan()
planning.review_plan()
execution.run_task()
verification.verify_output()
verification.generate_score()
correction.retry_task()
audit.store_log()
progress.status()
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Development Guide](docs/DEVELOPMENT.md)
- [Installation Guide](docs/INSTALLATION.md)
- [API Reference](docs/API_REFERENCE.md)

## License

MIT License - see [LICENSE](LICENSE) for details.