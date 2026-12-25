# AgentForge

**AgentForge v0.4.0 — Agent Execution Engine.** Turn a plain-language goal into coordinated specialist model calls, evidence-backed review, and a patch proposal that stays gated until you approve it.

AgentForge is a local-first engineering workbench. It provides project discovery, a static code graph, durable project memory, categorized workflows, and an opt-in execution engine. Configure an OpenAI-compatible provider, and AgentForge makes staged specialist calls, collects evidence and handoffs, has reviewers challenge the implementation, and saves a unified diff for your review. It never applies that proposal until you explicitly approve it.

### Quick install

```bash
uv tool install "agentforge-workbench[mcp,codegraph,postgres]"
agentforge inspect .
```

To start the MCP server directly, use `uvx --from "agentforge-workbench[mcp,codegraph,postgres]" agentforge-mcp`. Installing only the MCP server is `uvx --from "agentforge-workbench[mcp]" agentforge-mcp`. The distribution is named `agentforge-workbench`; `uvx agentforge-mcp` alone would try to find a separate distribution with that name.

### Sample graph benchmark

One synthetic run on the maintainer's Windows 11 machine (Python 3.15.3), with 1,000 Python files:

| Run | Result |
| --- | ---: |
| Cold graph index | 0.873 s |
| Warm incremental index | 0.154 s |

These are single-machine sample measurements, not a cross-platform performance guarantee. Run `python benchmarks/index_graph.py --files 1000` to repeat locally.

## What it does

- `agentforge init` creates a small `AGENTFORGE.md` project guide.
- `agentforge inspect` summarizes the project structure and detected technologies.
- `agentforge check` checks repository hygiene and common project essentials.
- `agentforge review` produces one compact context packet for an AI review.
- `agentforge graph` indexes supported-language definitions, imports, and static calls; `--impact TARGET` and `--search QUERY` query the local index.
- `agentforge verify` suggests standard project checks without running them; add `--run` to execute the listed commands.
- `agentforge skill list/show` discovers 59 bundled starter skills across six specialist categories, plus project/global `SKILL.md` files. Global skill directories are opt-in through `AGENTFORGE_SKILL_PATHS`.
- `agentforge diff-impact` estimates static impact from changed Git files; `agentforge pr-summary` reports factual Git diff metadata.
- `agentforge agent list/show` discovers seven bundled personas and project profiles; global roots are opt-in through `AGENTFORGE_AGENT_PATHS`.
- `agentforge route "..."` recommends skills and personas; `prepare` includes this routing with project context.
- `agentforge memory add/search/list/delete` stores and finds explicitly curated project decisions and lessons locally; deletion requires `--approve`.
- `agentforge db-inspect` inspects SQLite or PostgreSQL schemas in read-only mode; `db-query` runs bounded reads and supports policy-gated, explicitly approved writes. PostgreSQL needs the optional `postgres` extra.
- `agentforge writing <file>` returns heuristic prose suggestions without changing the file.
- `agentforge apply <patch.diff> --approve` applies a unified diff only when policy allows it, then verifies and rolls back affected files if checks fail.
- `agentforge plan "..."` writes a reviewable implementation plan without changing source files.
- `agentforge execute "..." --allow-context-upload` runs staged specialist calls through your configured OpenAI-compatible provider. It saves role handoffs, evidence, reviewer findings, and any proposed diff under `.agentforge/runs/`; it never edits source files.
- `agentforge apply-run <run-id> --approve` sends a reviewed proposal through policy checks, protected-path enforcement, verification, and rollback.
- Optional MCP server exposes project review, code graph and impact, skill discovery, verification planning, and combined `prepare_task` context plus a `build_with_agent` prompt.

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
agentforge inspect .
agentforge check .
agentforge review .
agentforge graph .
agentforge skill list .
agentforge agent list .
agentforge verify .
agentforge plan "Add user authentication"
```

To configure an OpenAI-compatible provider in PowerShell, set the model name that your provider supports and keep the API key only in your current shell session:

```powershell
$env:AGENTFORGE_MODEL = "your-provider-model"
$env:AGENTFORGE_API_KEY = "your-api-key"
agentforge execute "Add a health endpoint and tests" --allow-context-upload
agentforge apply-run <run-id> --approve
```

For a local OpenAI-compatible server, set `$env:AGENTFORGE_BASE_URL` to its `/v1` URL and omit the API key if the server does not require one. The execute command makes no source edits. Inspect `.agentforge/runs/<run-id>/run.json` and `proposal.diff` first. Applying a proposal still uses `.agentforge/policy.toml`; only the explicit approval flag can proceed past the default approval gate.

To install the MCP integration:

```bash
python -m pip install -e ".[mcp]"
agentforge-mcp
```

Configure your MCP-compatible client to launch `agentforge-mcp` from the project environment. The server uses stdio. It only reads paths inside its configured project root, which defaults to the launch directory. Set `AGENTFORGE_ROOT` in the server environment to select a different root. The optional `execute_task` MCP tool requires `allow_context_upload=true`; `apply_execution` separately requires `approved=true` and still enforces local policy.

For clients that use the common `mcpServers` command configuration, add an entry like this. Replace both paths with absolute paths. Use the executable from the environment where you installed AgentForge:

**Windows**

```json
{
  "mcpServers": {
    "agentforge": {
      "command": "C:\\path\\to\\AgentForge\\.venv\\Scripts\\agentforge-mcp.exe",
      "args": [],
      "env": {
        "AGENTFORGE_ROOT": "C:\\path\\to\\your\\project"
      }
    }
  }
}
```

**macOS or Linux**

```json
{
  "mcpServers": {
    "agentforge": {
      "command": "/path/to/AgentForge/.venv/bin/agentforge-mcp",
      "args": [],
      "env": {
        "AGENTFORGE_ROOT": "/path/to/your/project"
      }
    }
  }
}
```

Restart or refresh the client after saving its configuration. The MCP tools provide project context; your AI client decides when to call them and can use its own project editing tools to make approved changes.

### ChatGPT local plugin

The repository includes a local ChatGPT plugin package at `.agents/plugins/agentforge-chatgpt/` and a local marketplace at `.agents/plugins/marketplace.json`. It starts the AgentForge MCP server with `uv` from this checkout and enables the `mcp`, `codegraph`, and `postgres` extras. Install `uv` first. ChatGPT's local MCP plugin runtime is available in the desktop app; add or refresh the local marketplace after restarting ChatGPT Desktop. The plugin requires this repository checkout to stay available at the configured path.

## High-level command examples

```bash
agentforge init .
agentforge inspect ./my-app --json
agentforge check ./my-app --json
agentforge review ./my-app --json
agentforge graph ./my-app --impact authenticate --json
agentforge diff-impact ./my-app
agentforge pr-summary ./my-app
agentforge skill list ./my-app --json
agentforge skill show .agents/skills/qa-review/SKILL.md --root ./my-app
agentforge agent list ./my-app --json
agentforge agent show .claude/agents/architect.md --root ./my-app
agentforge verify ./my-app --run --json
agentforge plan "Add CSV export" --root ./my-app --out .agentforge/plans/csv-export.md
```

`check` reports findings with severity and a suggested next step. `verify` only proposes commands unless `--run` is present. It detects Python compile/test commands, scripts listed in a Node `package.json`, Rust test/lint commands, Go test/vet commands, Maven/Gradle, .NET, Ruby, Dockerfile/Compose checks, and Terraform format/validation. Some checks require the matching SDK or recent Docker BuildKit. Running verification can execute project-defined code; review the command list before opting in. AgentForge does not install dependencies or send project data to a model. JSON output is intended for agents and automation.

`graph` supports Python without extra packages and JavaScript, TypeScript/TSX, Go, Rust, Java, and C# through the optional `codegraph` extra. It stores a content-hash incremental index at `.agentforge/graph.db`; use `--impact` for a static affected-caller/importer estimate and `--search` for local FTS symbol/docstring search. Tree-sitter grammar files can download on first use; run `agentforge graph --warmup` while online before offline use. If a grammar cannot be downloaded, connect to the network and retry `agentforge graph --warmup`, then rerun graphing. Static analysis can miss dynamic dispatch, aliases, reflection, and generated code. `skill` and `agent` read project-local instructions but never execute their scripts or spawn agents. See [Plugin integrations](PLUGIN_INTEGRATIONS.md) for how AgentForge composes with specialist plugins and skill libraries.

`agentforge prepare "goal"` returns a compact task packet with project checks, matching local skills and personas, graph context, verification suggestions, and a draft plan. The MCP server exposes the same feature as `prepare_task`. It indexes local source into SQLite, but does not edit project source or execute commands.

Project memory is an explicit learning loop inspired by the persistent memory and session search described by [Hermes Agent](https://github.com/NousResearch/hermes-agent). Save durable engineering decisions with `agentforge memory add "Title" "Lesson or decision" --tag architecture`; `prepare` automatically includes matching notes, and `agentforge memory search "query"` searches locally with SQLite FTS5. Notes live in `.agentforge/memory.db`, are excluded from Git and project source scans, and are only added or deleted through explicit requests. AgentForge does not store conversation transcripts or autonomously rewrite skills.

`diff-impact` covers staged, unstaged, and untracked Git changes by default. Add `--base origin/main` to compare a committed branch range. `pr-summary` reports changed paths and line counts; it does not infer intent or generate review comments.

Fifty-nine starter skills ship with the package: eleven core engineering skills plus eight each for Vibe Coding, UI Design, Security, Marketing, Video Editing, and Automation & DevOps. They include original workflows for Playwright, MCP building, accessibility, static analysis, differential review, authorized web fuzzing, supply-chain audits, campaign planning, video quality control, CI, Docker, and Terraform. `agentforge skill list .` displays their categories, and task routing uses category metadata. Set `AGENTFORGE_SKILL_PATHS` to one or more directories (semicolon separated on Windows, colon separated on Unix) to opt in to global `SKILL.md` discovery. Listed skill text is untrusted guidance and is never executed.

Set `AGENTFORGE_AGENT_PATHS` the same way to opt in to global Markdown personas. These files are advisory text; AgentForge does not start separate agents.

Optional dependency groups are independent: `[mcp]` installs the MCP server SDK, `[codegraph]` installs Tree-sitter language parsers, and `[postgres]` installs the PostgreSQL driver. Install any combination with `python -m pip install -e ".[mcp,codegraph,postgres]"`; `[dev]` includes test, MCP, Tree-sitter, Ruff, and mypy dependencies.

For database access, set `AGENTFORGE_DSN` to a SQLite file path or PostgreSQL DSN. Install PostgreSQL support with `python -m pip install -e ".[postgres]"`. If it is unset, the command reports `Set the AGENTFORGE_DSN environment variable`; set it in the process environment and retry. `db-inspect` returns schema objects and can explain a `SELECT`/`WITH` query. `db-query` accepts one bounded read query by default. Writes require `allow_database_writes = true` in `.agentforge/policy.toml`, `--write`, and `--approve`; AgentForge uses a transaction and never stores the DSN. Use a least-privilege database role as an additional guard.

The `writing` command detects named formulaic phrases, filler, word choice, and long sentences while skipping code fences and links. `--propose-rewrite` returns a separate low-risk phrase-edit proposal and never changes the source. Context and voice still need a human or connected model review.

`agentforge crew "goal"` (and the MCP `agent_workflow` tool) produce a staged orchestration plan. `agentforge execute` now runs the selected specialist roles through an OpenAI-compatible model endpoint: discovery and review calls can run in parallel, implementation receives prior handoffs, and the reviewer checks the proposed diff. This is role orchestration through model calls, not independent long-running agents with their own tools or background sessions. Set `AGENTFORGE_MODEL`, `AGENTFORGE_API_KEY` (or `OPENAI_API_KEY`), and optionally `AGENTFORGE_BASE_URL`. Local OpenAI-compatible services can use a localhost base URL without an API key. Execution requires `--allow-context-upload`; source context is bounded and excludes `.env*`, `.git`, `.agentforge`, `secrets/`, and common private-key files. Check your provider's data handling before opting in.

Hermes also includes a personal agent loop, messaging gateway, scheduled tasks, model/provider routing, terminal backends, and delegated agent execution. Those features require a running model agent and platform-specific services; AgentForge remains a repository workbench, so it provides advisory role handoffs and project workflows for the connected host instead of running an independent assistant or background scheduler.

### Graph, policy, and history

```bash
python -m pip install -e ".[codegraph]"
agentforge graph .
agentforge graph . --impact src/package/module.py
agentforge graph . --impact normalize
agentforge graph . --search "normalize input"
agentforge prepare "add input validation"
```

Create `.agentforge/policy.toml` to constrain verification:

```toml
[policy]
# Empty means no explicit allowlist. Otherwise every proposed command must match.
allowed_commands = []
protected_paths = [".env", "secrets/**"]
required_checks = ["Run Python tests"]
require_approval = true
allow_security_override = false
```

When configured, `verify --run` refuses to run if a required check is unavailable or any proposed command is outside `allowed_commands`. `apply` requires `--approve` by default, rejects patches touching protected paths, and runs verification after applying. If verification fails or is blocked, AgentForge restores affected files from pre-apply snapshots and reports rollback errors. An absent policy still requires `--approve`; use a policy allowlist to constrain the checks it may run. History summaries are appended to `.agentforge/history/events.jsonl`; they include action/status/counts and a digest for task goals, not raw command output or goal text.

By default, `.env`, `.env.*`, `.git/**`, `.agentforge/**`, and `secrets/**` are protected from patch application. Custom `protected_paths` entries add to this built-in list; they cannot remove defaults. To deliberately bypass protections for one patch, set `allow_security_override = true` in `.agentforge/policy.toml` and pass both `--approve --security-override`. Without both explicit choices, protected paths remain blocked.

### Benchmark and releases

Run `python benchmarks/index_graph.py --files 1000` for a synthetic cold/warm index comparison. On the maintainer's Windows 11 machine with Python 3.15.3, one local run indexed 1,000 files in 0.873 seconds cold and reused all 1,000 in 0.154 seconds warm. These are sample measurements from one machine, not a cross-platform guarantee.

`.github/workflows/release.yml` builds distributions and publishes when a `v*` tag is pushed. Configure the PyPI trusted publisher for the GitHub owner/repository and workflow name `release.yml`, then push a tag matching the package version. The v0.4.0 source and plugin metadata are synchronized; this change does not publish a release.

## The “agentic brain” idea

Use a short feedback loop: **understand → plan → confirm → act → verify → report**. The host AI reasons about the task and chooses tools. AgentForge gives it project facts, check results, verification commands, a structured plan, and a reusable MCP prompt for the workflow. This keeps the model choice and secrets with the user or host application while the repo provides the “brain’s” project workflow.

### Suggested roadmap

1. Add framework-aware route and test mapping to the static graph.
2. Add measured routing and impact evaluations across large monorepos.
3. Add host-specific adapters only where a supported delegation API can return role results safely.
4. Add scheduled project audits behind explicit local scheduling and command policies.

## Safety model

Inspection does not edit project source. `check`, `review`, `verify`, and `prepare` append compact history records; graph queries update the local SQLite index unless `--no-update` is used. The CLI `init`, `plan --out`, and approved `apply` commands write files. `verify --run` and approved patch application execute verification commands, which can run project code. MCP project tools confine paths to the configured project root; patch application requires approval and blocks protected paths unless policy and the per-call security override both allow it. Graph database and history writes stay under `.agentforge/`.

## Development

```bash
python -m pip install -e ".[mcp]"
python -m pip install -e ".[dev]"
python -m pytest -q
```

GitHub Actions runs the test suite on Windows and Ubuntu with Python 3.10, 3.12, 3.14, and 3.15.

Issues and contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Publish on GitHub

Create an empty repository on GitHub, then from this folder run:

```bash
git remote add origin https://github.com/<your-username>/AgentForge.git
git add .
git commit -m "Initial AgentForge workbench"
git branch -M main
git push -u origin main
```

Replace `<your-username>` with your GitHub username. The repo name is a working choice; check that it is available before publishing.

## Name and positioning

“AgentForge” is a working name. Other options: **ProjectPilot**, **BuildBrain**, or **RepoPilot**. Before publishing, check GitHub and package-name availability and choose a license that matches your intended use.
