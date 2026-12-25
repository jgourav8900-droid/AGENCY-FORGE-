"""Command line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .applyflow import apply_patch
from .codegraph import prewarm_parsers
from .core import (
    check_project,
    draft_plan,
    inspect_project,
    review_project,
    run_verification,
    to_json,
    verification_plan,
)
from .dbinspect import inspect_database, query_database
from .execution import apply_execution, execute_task
from .git_tools import diff_impact, pr_summary
from .graph_index import impact_analysis, load_graph, search_symbols
from .history import record
from .memory import add_memory, delete_memory, list_memories, search_memories
from .skills import list_agent_profiles, list_skills, read_agent_profile, read_skill
from .tasks import prepare_task, route_task
from .workflows import plan_agent_workflow
from .writing import review_writing


def main() -> None:
    result: Any
    parser = argparse.ArgumentParser(
        prog="agentforge", description="High-level project tools for AI agents"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "check", "review"):
        sub = commands.add_parser(name)
        sub.add_argument("root", nargs="?", default=".")
        sub.add_argument("--json", action="store_true", dest="as_json")
    init = commands.add_parser("init", help="create an AGENTFORGE.md project guide")
    init.add_argument("root", nargs="?", default=".")
    plan = commands.add_parser("plan", help="draft a reviewable project plan")
    plan.add_argument("goal")
    plan.add_argument("--root", default=".")
    plan.add_argument("--out")
    verify = commands.add_parser("verify", help="show standard checks; add --run to execute them")
    verify.add_argument("root", nargs="?", default=".")
    verify.add_argument("--run", action="store_true", help="execute the listed project commands")
    verify.add_argument("--json", action="store_true", dest="as_json")
    graph = commands.add_parser(
        "graph", help="index supported languages and query static dependencies"
    )
    graph.add_argument("root", nargs="?", default=".")
    graph.add_argument("--json", action="store_true", dest="as_json")
    graph.add_argument("--callers", metavar="SYMBOL", help="show static call sites for one symbol")
    graph.add_argument("--impact", metavar="TARGET", help="estimate affected callers and importers")
    graph.add_argument(
        "--search", metavar="QUERY", help="search indexed symbol names and docstrings"
    )
    graph.add_argument(
        "--no-update", action="store_true", help="query the existing index without re-indexing"
    )
    graph.add_argument(
        "--warmup", action="store_true", help="download common tree-sitter grammars for offline use"
    )
    prepare = commands.add_parser("prepare", help="assemble a task context packet")
    prepare.add_argument("goal")
    prepare.add_argument("--root", default=".")
    prepare.add_argument("--json", action="store_true", dest="as_json")
    memory = commands.add_parser("memory", help="save and search project-local engineering notes")
    memory_commands = memory.add_subparsers(dest="memory_command", required=True)
    memory_add = memory_commands.add_parser("add", help="explicitly save a project note")
    memory_add.add_argument("title")
    memory_add.add_argument("content")
    memory_add.add_argument("--tag", action="append", default=[])
    memory_add.add_argument("--root", default=".")
    memory_add.add_argument("--json", action="store_true", dest="as_json")
    memory_search = memory_commands.add_parser("search", help="search saved project notes")
    memory_search.add_argument("query")
    memory_search.add_argument("--root", default=".")
    memory_search.add_argument("--limit", type=int, default=10)
    memory_search.add_argument("--json", action="store_true", dest="as_json")
    memory_list = memory_commands.add_parser("list", help="list saved project notes")
    memory_list.add_argument("--root", default=".")
    memory_list.add_argument("--limit", type=int, default=20)
    memory_list.add_argument("--json", action="store_true", dest="as_json")
    memory_delete = memory_commands.add_parser(
        "delete", help="delete a saved note after explicit approval"
    )
    memory_delete.add_argument("memory_id", type=int)
    memory_delete.add_argument("--approve", action="store_true")
    memory_delete.add_argument("--root", default=".")
    memory_delete.add_argument("--json", action="store_true", dest="as_json")
    route = commands.add_parser(
        "route", help="recommend relevant skills and agent personas for a goal"
    )
    route.add_argument("goal")
    route.add_argument("--root", default=".")
    route.add_argument("--json", action="store_true", dest="as_json")
    database = commands.add_parser(
        "db-inspect", help="read-only SQLite/PostgreSQL schema and query-plan inspection"
    )
    database.add_argument("--engine", choices=("sqlite", "postgres"), required=True)
    database.add_argument(
        "--dsn-env", default="AGENTFORGE_DSN", help="environment variable containing a DSN/path"
    )
    database.add_argument("--explain", help="read-only SELECT/WITH query to explain")
    database.add_argument("--json", action="store_true", dest="as_json")
    db_query = commands.add_parser(
        "db-query", help="run a bounded read query or explicitly approved policy-authorized write"
    )
    db_query.add_argument("sql")
    db_query.add_argument("--engine", choices=("sqlite", "postgres"), required=True)
    db_query.add_argument("--dsn-env", default="AGENTFORGE_DSN")
    db_query.add_argument("--root", default=".")
    db_query.add_argument(
        "--write",
        action="store_true",
        help="request a write transaction; policy must also allow it",
    )
    db_query.add_argument("--approve", action="store_true", help="approve this write transaction")
    db_query.add_argument("--json", action="store_true", dest="as_json")
    writing = commands.add_parser(
        "writing", help="review a text file for heuristic prose improvements"
    )
    writing.add_argument("file")
    writing.add_argument("--json", action="store_true", dest="as_json")
    writing.add_argument(
        "--propose-rewrite",
        action="store_true",
        help="include a reviewable low-risk rewrite proposal; never edits the source",
    )
    apply_cmd = commands.add_parser(
        "apply", help="apply a unified patch under policy and roll back if verification fails"
    )
    apply_cmd.add_argument("patch_file")
    apply_cmd.add_argument("--root", default=".")
    apply_cmd.add_argument(
        "--approve", action="store_true", help="explicitly approve applying this patch"
    )
    apply_cmd.add_argument(
        "--security-override",
        action="store_true",
        help="bypass protected paths only when policy enables allow_security_override",
    )
    apply_cmd.add_argument("--json", action="store_true", dest="as_json")
    crew = commands.add_parser(
        "crew", help="draft a coordinated specialist-role workflow for a goal"
    )
    crew.add_argument("goal")
    crew.add_argument("--root", default=".")
    crew.add_argument("--json", action="store_true", dest="as_json")
    execute = commands.add_parser(
        "execute", help="run staged LLM specialist roles and save a reviewed patch proposal"
    )
    execute.add_argument("goal")
    execute.add_argument("--root", default=".")
    execute.add_argument(
        "--allow-context-upload",
        action="store_true",
        help="explicitly allow sending bounded project source context to the configured LLM provider",
    )
    execute.add_argument("--json", action="store_true", dest="as_json")
    apply_run = commands.add_parser(
        "apply-run", help="apply a saved execution proposal after specialist review"
    )
    apply_run.add_argument("run_id")
    apply_run.add_argument("--root", default=".")
    apply_run.add_argument(
        "--approve", action="store_true", help="approve the proposed source changes"
    )
    apply_run.add_argument("--json", action="store_true", dest="as_json")
    diff_cmd = commands.add_parser(
        "diff-impact", help="estimate graph impact for changed Git files"
    )
    diff_cmd.add_argument("root", nargs="?", default=".")
    diff_cmd.add_argument("--base", help="compare committed changes from BASE to HEAD")
    diff_cmd.add_argument("--json", action="store_true", dest="as_json")
    pr_cmd = commands.add_parser("pr-summary", help="summarize local Git diff metadata")
    pr_cmd.add_argument("root", nargs="?", default=".")
    pr_cmd.add_argument("--base", help="summarize committed changes from BASE to HEAD")
    pr_cmd.add_argument("--json", action="store_true", dest="as_json")
    skill = commands.add_parser("skill", help="list or read project-local agent skills")
    skill_commands = skill.add_subparsers(dest="skill_command", required=True)
    skill_list = skill_commands.add_parser("list")
    skill_list.add_argument("root", nargs="?", default=".")
    skill_list.add_argument("--json", action="store_true", dest="as_json")
    skill_show = skill_commands.add_parser("show")
    skill_show.add_argument("skill_id")
    skill_show.add_argument("--root", default=".")
    skill_show.add_argument("--json", action="store_true", dest="as_json")
    agent = commands.add_parser("agent", help="list or read project-local role/persona profiles")
    agent_commands = agent.add_subparsers(dest="agent_command", required=True)
    agent_list = agent_commands.add_parser("list")
    agent_list.add_argument("root", nargs="?", default=".")
    agent_list.add_argument("--json", action="store_true", dest="as_json")
    agent_show = agent_commands.add_parser("show")
    agent_show.add_argument("profile_id")
    agent_show.add_argument("--root", default=".")
    agent_show.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            result = inspect_project(args.root)
            print(
                to_json(result)
                if args.as_json
                else f"Project: {result['root']}\nFiles: {result['file_count']}\nTechnology: {', '.join(result['technologies'])}\nTop level: {', '.join(result['top_level'])}"
            )
        elif args.command == "check":
            result = check_project(args.root)
            print(
                to_json(result)
                if args.as_json
                else f"{result['status']}: {result['summary']}\n"
                + "\n".join(
                    f"[{x['severity']}] {x['message']} Next: {x['next_step']}"
                    for x in result["findings"]
                )
            )
            if result["status"] == "needs_attention":
                sys.exit(1)
        elif args.command == "review":
            result = review_project(args.root)
            print(
                to_json(result)
                if args.as_json
                else f"Project: {result['project']['root']}\nTechnology: {', '.join(result['project']['technologies'])}\n{result['checks']['summary']}\n"
                + "\n".join(
                    f"[{x['severity']}] {x['message']}" for x in result["checks"]["findings"]
                )
            )
        elif args.command == "verify":
            result = run_verification(args.root) if args.run else verification_plan(args.root)
            if args.as_json:
                print(to_json(result))
            elif args.run:
                print(f"Verification status: {result['status']}")
                for item in result["results"]:
                    print(f"[{item['status']}] {' '.join(item['command'])}")
                    if item.get("error"):
                        print(item["error"])
                    if item.get("stderr"):
                        print(item["stderr"])
                if result["status"] == "failed":
                    sys.exit(1)
            else:
                print("Commands proposed (not run):")
                for item in result["commands"]:
                    print(f"- {item['label']}: {' '.join(item['command'])}")
                print(result["note"])
        elif args.command == "skill":
            if args.skill_command == "list":
                result = list_skills(args.root)
                print(
                    to_json(result)
                    if args.as_json
                    else (
                        "\n".join(
                            f"{item['name']} [{item['category'] or 'General'}] — {item['id']}: {item['description']}"
                            for item in result
                        )
                        or "No project-local skills found."
                    )
                )
            else:
                result = read_skill(args.root, args.skill_id)
                print(to_json(result) if args.as_json else result["content"])
        elif args.command == "graph":
            if args.warmup:
                result = prewarm_parsers()
            elif args.search:
                result = search_symbols(args.root, args.search)
            else:
                graph_result = load_graph(args.root, update=not args.no_update)
                result = impact_analysis(graph_result, args.impact) if args.impact else graph_result
                if args.callers:
                    result = {
                        "symbol": args.callers,
                        "callers": [
                            e
                            for e in graph_result["calls"]
                            if e["callee"] == args.callers
                            or e["callee"].endswith("." + args.callers)
                            or (e.get("resolved_to") or "").endswith("::" + args.callers)
                        ],
                        "syntax_errors": graph_result["syntax_errors"],
                    }
                record(args.root, "graph", "indexed", {"file_count": len(graph_result["modules"])})
            if args.as_json:
                print(to_json(result))
            elif args.warmup:
                print(f"Prepared grammars: {', '.join(result['downloaded_languages'])}")
            elif args.search:
                print(f"Search results for {args.search}: {len(result['results'])}")
                for item in result["results"]:
                    print(f"- {item['qualified_name']} ({item['file']})")
            elif args.callers:
                print(f"Call sites for {args.callers}: {len(result['callers'])}")
                for edge in result["callers"]:
                    print(
                        f"- {edge['caller']} at line {edge['line']} ({edge.get('resolution', 'unresolved')})"
                    )
            elif args.impact:
                print(
                    f"Impact estimate for {args.impact}: {len(result['affected_files'])} files, {len(result['callers'])} callers, {len(result['importers'])} importers"
                )
                for file in result["affected_files"]:
                    print(f"- {file}")
            else:
                print(
                    f"Modules: {len(result['modules'])}; languages: {', '.join(result['languages'])}; symbols: {len(result['symbols'])}; imports: {len(result['imports'])}; calls: {len(result['calls'])}; syntax errors: {len(result['syntax_errors'])}"
                )
                if result["truncated"]:
                    print("Graph truncated at its configured safety limit.")
        elif args.command == "agent":
            if args.agent_command == "list":
                result = list_agent_profiles(args.root)
                print(
                    to_json(result)
                    if args.as_json
                    else (
                        "\n".join(
                            f"{item['name']} — {item['id']}: {item['description']}"
                            for item in result
                        )
                        or "No project-local agent profiles found."
                    )
                )
            else:
                result = read_agent_profile(args.root, args.profile_id)
                print(to_json(result) if args.as_json else result["content"])
        elif args.command == "init":
            root = Path(args.root).resolve()
            root.mkdir(parents=True, exist_ok=True)
            target = root / "AGENTFORGE.md"
            if target.exists():
                raise ValueError(f"Refusing to overwrite existing file: {target}")
            target.write_text(
                "# AgentForge project guide\n\n## Goal\nDescribe what this project does.\n\n## Conventions\n- Read existing code and tests before editing.\n- Explain a plan before broad changes.\n- Run relevant checks and summarize results.\n- Ask before destructive actions or external side effects.\n",
                encoding="utf-8",
            )
            print(f"Created {target}")
        elif args.command == "plan":
            content = draft_plan(args.goal, args.root)
            if args.out:
                target = Path(args.out).resolve()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                print(f"Wrote draft plan to {target}")
            else:
                print(content)
        elif args.command == "prepare":
            result = prepare_task(args.goal, args.root)
            print(
                to_json(result)
                if args.as_json
                else f"Prepared task: {result['goal']}\nRelevant symbols: {len(result['relevant_symbols'])}\nSkills: {len(result['skill_matches'])}; personas: {len(result['agent_matches'])}\nVerification commands: {len(result['verification']['commands'])}"
            )
        elif args.command == "memory":
            if args.memory_command == "add":
                result = add_memory(args.root, args.title, args.content, args.tag)
                print(
                    to_json(result)
                    if args.as_json
                    else f"Saved project memory #{result['id']}: {result['title']}"
                )
            elif args.memory_command == "search":
                result = search_memories(args.root, args.query, args.limit)
                print(
                    to_json(result)
                    if args.as_json
                    else (
                        "\n".join(
                            f"#{item['id']} {item['title']} [{', '.join(item['tags'])}]\n{item['content']}"
                            for item in result
                        )
                        or "No matching project memories."
                    )
                )
            elif args.memory_command == "list":
                result = list_memories(args.root, args.limit)
                print(
                    to_json(result)
                    if args.as_json
                    else (
                        "\n".join(
                            f"#{item['id']} {item['title']} [{', '.join(item['tags'])}]"
                            for item in result
                        )
                        or "No project memories saved."
                    )
                )
            else:
                result = delete_memory(args.root, args.memory_id, args.approve)
                print(
                    to_json(result) if args.as_json else f"Memory delete status: {result['status']}"
                )
        elif args.command == "route":
            result = route_task(args.goal, args.root)
            print(
                to_json(result)
                if args.as_json
                else "Recommended skills: "
                + (", ".join(item["name"] for item in result["skills"]) or "none")
                + "\nRecommended personas: "
                + (", ".join(item["name"] for item in result["agent_profiles"]) or "none")
            )
        elif args.command == "db-inspect":
            result = inspect_database(args.engine, args.dsn_env, args.explain)
            print(
                to_json(result)
                if args.as_json
                else f"{result['engine']} read-only: {len(result['objects'])} objects; {len(result['explain_plan'])} plan rows"
            )
        elif args.command == "db-query":
            result = query_database(
                args.engine,
                args.sql,
                args.dsn_env,
                write=args.write,
                approved=args.approve,
                root=args.root,
            )
            print(
                to_json(result)
                if args.as_json
                else f"{result['engine']} query complete; read_only={result['read_only']}; rows={len(result['rows'])}; affected={result['rows_affected']}"
            )
        elif args.command == "writing":
            result = review_writing(args.file, args.propose_rewrite)
            print(
                to_json(result)
                if args.as_json
                else f"Writing suggestions: {len(result['findings'])}\n"
                + "\n".join(
                    f"line {item['line']}: {item['message']}" for item in result["findings"]
                )
                + (
                    "\n\nProposed text (source unchanged):\n" + result["proposed_text"]
                    if args.propose_rewrite
                    else ""
                )
            )
        elif args.command == "apply":
            result = apply_patch(args.root, args.patch_file, args.approve, args.security_override)
            print(to_json(result) if args.as_json else f"Apply status: {result['status']}")
        elif args.command == "crew":
            result = plan_agent_workflow(args.goal, args.root)
            display = " → ".join(
                " + ".join(result["roles"][step - 1]["role"] for step in stage["role_steps"])
                for stage in result["stages"]
            )
            print(
                to_json(result)
                if args.as_json
                else "Role workflow: "
                + display
                + "\nParallel stages can be delegated concurrently by the connected host; AgentForge does not spawn model agents itself."
            )
        elif args.command == "execute":
            result = execute_task(
                args.root,
                args.goal,
                allow_context_upload=args.allow_context_upload,
            )
            print(
                to_json(result)
                if args.as_json
                else f"Execution proposal: {result['run_id']} ({result['status']})\n"
                f"Specialist calls: {len(result['role_results'])}\n"
                f"Patch: {result['patch_file'] or 'none'}\n"
                "Review the saved run, then apply explicitly with agentforge apply-run <run-id> --approve."
            )
        elif args.command == "apply-run":
            result = apply_execution(args.root, args.run_id, approved=args.approve)
            print(to_json(result) if args.as_json else f"Apply status: {result['status']}")
        elif args.command == "diff-impact":
            result = diff_impact(args.root, args.base)
            print(
                to_json(result)
                if args.as_json
                else f"Changed files: {len(result['files'])}; affected files: {len(result['affected_files'])}; caller edges: {result['caller_edges']}; importer edges: {result['importer_edges']}\n"
                + "\n".join(f"- {name}" for name in result["affected_files"])
            )
        elif args.command == "pr-summary":
            result = pr_summary(args.root, args.base)
            print(
                to_json(result)
                if args.as_json
                else f"{result['summary']}\nFiles: {', '.join(result['files'])}\nLines: +{result['lines_added']} / -{result['lines_removed']}"
            )
    except (OSError, ValueError) as exc:
        parser.exit(2, f"agentforge: error: {exc}\n")


if __name__ == "__main__":
    main()
