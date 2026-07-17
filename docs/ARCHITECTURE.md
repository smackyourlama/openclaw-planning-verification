# OpenClaw Planning + Verification System Architecture

## Overview

The Planning + Verification System (PVS) transforms OpenClaw from a direct-response agent into a structured task execution system with explicit planning, execution, verification, and correction loops.

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        User Request                              │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      PLANNER ENGINE                              │
│  • Analyzes request                                              │
│  • Determines: objective, constraints, dependencies, risks      │
│  • Identifies: required tools, files, success criteria          │
│  • Output: ExecutionPlan                                        │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    TASK DECOMPOSER                               │
│  • Breaks plan into atomic tasks                                │
│  • Each task: goal, completion criteria, independence           │
│  • Output: TaskGraph (DAG of tasks)                             │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   EXECUTION MANAGER                              │
│  • Executes tasks in topological order                          │
│  • Tracks state: Pending → Running → Completed/Failed/Blocked   │
│  • Handles retries with exponential backoff                     │
│  • Records outputs for verification                             │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   VERIFICATION ENGINE                            │
│  • Requirement Verification: satisfies original request?        │
│  • Logic Verification: reasoning sound?                         │
│  • Consistency Verification: no contradictions?                 │
│  • Completeness Verification: nothing missing?                  │
│  • Safety Verification: actions safe?                           │
│  • Task-specific checks (syntax, tests, sources, etc.)          │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   CORRECTION ENGINE                              │
│  • On verification failure: analyze → fix → re-verify           │
│  • Max retries configurable (default: 3)                        │
│  • Escalates to human on exhaustion                             │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   QUALITY SCORING                                │
│  • Accuracy, Completeness, Maintainability, Security, Performance│
│  • Overall score; < 8.5 triggers correction cycle               │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FINAL OUTPUT                                │
│  • Result + verification summary + quality score + audit log    │
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow

1. **Request Ingestion** → Normalized request object with context
2. **Planning Phase** → LLM generates structured ExecutionPlan (JSON)
3. **Decomposition** → Plan split into TaskGraph with dependencies
4. **Execution Loop** → For each task: execute → record output → verify
5. **Verification** → Multi-dimensional checks against criteria
6. **Correction** → If failed, analyze root cause, apply fix, re-verify
6. **Scoring** → Aggregate quality metrics
7. **Output** → Formatted result with full audit trail

## Database Schema

### Tables

- `execution_plans` - Top-level plans with metadata
- `tasks` - Individual tasks with state, dependencies, outputs
- `verification_results` - Per-task verification outcomes
- `corrections` - Correction attempts and outcomes
- `audit_log` - Immutable event log
- `quality_scores` - Per-execution quality metrics

## LLM Integration

- Planner uses structured output (JSON schema) for deterministic plans
- Verifier uses structured output for consistent checks
- Corrector uses LLM for fix generation
- All prompts versioned and testable

## Configuration

Environment variables:
- `OPV_DB_URL` - SQLite/PostgreSQL connection string
- `OPV_LLM_PROVIDER` - openai|ollama|anthropic
- `OPV_LLM_MODEL` - Model name
- `OPV_MAX_RETRIES` - Correction retry limit (default: 3)
- `OPV_QUALITY_THRESHOLD` - Minimum quality score (default: 8.5)
- `OPV_VERIFY_CODE` - Enable code verification (default: true)

## Extension Points

- Custom verifiers via `VerificationPlugin` interface
- Custom correctors via `CorrectionStrategy` interface
- Custom scorers via `QualityScorer` interface
- Task executors for different task types (code, research, docs, etc.)