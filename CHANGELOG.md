# Changelog

## 0.4.0 — 2026-12-25

### Added

- Opt-in OpenAI-compatible LLM execution for staged specialist roles, parallel discovery/review calls, structured evidence and handoffs, and reviewer challenges.
- Bounded source-context sharing with an explicit CLI/MCP opt-in; proposals are saved under `.agentforge/runs/` and never applied automatically.
- `apply-run` and MCP `apply_execution` to route reviewed proposals through existing approval, protected-path, verification, and rollback controls.
- Provider configuration through `AGENTFORGE_MODEL`, `AGENTFORGE_BASE_URL`, and `AGENTFORGE_API_KEY` (or `OPENAI_API_KEY`); localhost OpenAI-compatible endpoints are supported.

## 0.3.0 — 2026-12-25

### Added

- Multi-language static code graph with incremental SQLite indexing, impact queries, and local symbol search.
- Project memory, 59 categorized built-in skills, seven persona profiles, role workflow plans, and the combined `prepare_task` MCP tool.
- Approval-gated patch application with policy checks, verification, and rollback.
- SQLite and optional PostgreSQL read-only inspection and bounded query support.
- ChatGPT local plugin package and host-facing workflow instructions.
- Golden routing coverage for 28 representative goals, plus CI lint, format, type, and optional PostgreSQL dependency coverage.

### Changed

- Versioned package metadata, plugin manifests, and lockfile as `0.3.0`.
- Clarified optional dependency installation, offline grammar recovery, DSN setup, and sample graph benchmark documentation.

