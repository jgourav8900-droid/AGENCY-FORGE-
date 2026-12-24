# Plugin integrations

AgentForge is a local project workbench. It combines a multi-language static graph, Git change impact, task-to-skill/persona recommendations, starter workflow packs, read-only database inspection, and heuristic prose review. It does not spawn specialist subagents or provide hosted team memory.

The screenshots show plugin names, not repository URLs or installed versions. Several names are used by more than one public project. The sources below verify representative upstream projects; they do not prove which exact versions are installed in your AI client.

## What the screenshot names refer to

| Name | Kind and verified purpose | How it fits with AgentForge |
| --- | --- | --- |
| Graphify | Optional hosted MCP service for indexed repositories, graph queries, repository memory, and review status. | AgentForge builds a local multi-language SQLite graph and reports Git change impact. Graphify retains hosted/shared repository memory; AgentForge does not provide that service. |
| Agency Agents | A collection of specialist agent personas with domain workflows and deliverables. | AgentForge ships seven starter personas, global/project discovery, and a dependency-ordered `crew` workflow with explicit handoffs and gates. Its host-neutral plan can be delegated by a connected agent runtime; AgentForge does not spawn models itself. |
| Antigravity Awesome Skills | A large catalog of skills, bundles, and workflows with install paths for multiple coding agents. | AgentForge bundles 59 starter skills total, including eleven core engineering skills and six specialist categories, and can discover project/global `SKILL.md` packs. The external catalog remains larger. |
| Antigravity Skills | This name is not unique. Multiple public repositories use it, and the screenshot does not show a publisher or version. One repository advertises a skill-vault CLI; other libraries have different contents and installation details. | AgentForge reads the common `SKILL.md` format from supported project directories; check the exact source and license before importing a pack. |
| postgres-mcp | A separate MCP server for PostgreSQL connections, query work, analytics, schema design, and diagnostics. | AgentForge supports schema inspection, explain plans, bounded reads, and optional writes behind a project policy plus explicit flags. The specialist server retains broader connection management, analytics, and import workflows. |
| Unslop | A writing-oriented skill/scanner for revising prose while preserving meaning and voice. More than one public project uses this name. | AgentForge now reports named prose patterns and can propose a separate low-risk phrase rewrite. It still lacks learned voice matching and model-assisted deep rewriting. |

## Project-local skills supported by AgentForge

AgentForge searches these directories for `SKILL.md` files:

```text
.agentforge/skills/
.agents/skills/
.agent/skills/
.claude/skills/
.codex/skills/
.cursor/skills/
.gemini/skills/
.github/skills/
skills/
```

Use `agentforge skill list .` to see what it finds. Use `agentforge skill show <relative-path> --root .` to read a skill. The MCP server exposes matching `list_skills` and `read_skill` tools. AgentForge never executes the skill or its scripts. Review a skill’s source, scripts, prerequisites, and license before following its instructions.

Example: a project-local pack at `.agents/skills/qa-review/SKILL.md` can be found by AgentForge and handed to the connected AI client for a review task. Global roots are searched only when explicitly set through `AGENTFORGE_SKILL_PATHS`. Skill text remains untrusted and is never executed.

For Markdown personas such as Agency Agents, `agent list` and `agent show` support project-local files under `.agentforge/agents/`, `.agents/agents/`, `.claude/agents/`, `.codex/agents/`, `.cursor/agents/`, `.gemini/agents/`, and `agents/`, configured global Markdown profiles, plus seven built-in personas. The `crew` command adds ordered role cards and handoff criteria. AgentForge itself does not launch model subagents. Some providers store agents as TOML or other formats, which AgentForge does not import.

## Connect multiple MCP servers

MCP clients can usually connect to more than one server. Configure AgentForge and a database or hosted graph server as separate entries in the same client. Avoid proxying credentials through AgentForge, and don’t install the same server twice through both a plugin marketplace and a manual server entry.

Most AgentForge tools inspect local data. Graph indexing and history create files under `.agentforge/`; verification can execute explicitly requested checks. Scoped patch application requires approval, checks protected paths, runs verification, and restores affected files if verification fails. Database reads default to read-only transactions. Database writes require `allow_database_writes = true` plus `--write` and `--approve`, and use environment-only DSNs. Graphify repository graph tools are read-only, while some of its memory tools can save notes.

## Sources checked

- [Graphify for Codex, official plugin source](https://github.com/Graphify-Labs/graphify-codex-plugin)
- [Agency Agents, upstream repository](https://github.com/msitarzewski/agency-agents)
- [Agentic Awesome Skills, user guide](https://github.com/sickn33/agentic-awesome-skills/blob/main/docs/users/getting-started.md)
- [Antigravity Skills Vault package metadata](https://github.com/rmyndharis/antigravity-skills/blob/main/package.json)
- [Microsoft PostgreSQL MCP server](https://github.com/microsoft/postgres-mcp)
- [Unslop agent skill](https://github.com/theclaymethod/unslop)

These projects change independently. Check their current releases, license, permissions, and installation instructions before using or redistributing them. AgentForge does not bundle their code or credentials.
