import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters


def test_mcp_stdio_tool_and_prompt_roundtrip(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(
        "def check():\n    return True\n\ndef run():\n    return check()\n", encoding="utf-8"
    )
    env = os.environ.copy()
    env["AGENTFORGE_ROOT"] = str(tmp_path)
    source = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentforge.mcp_server"],
        env=env,
    )

    async def exercise_server() -> None:
        async with Client(server) as client:
            tools = await client.list_tools()
            prompts = await client.list_prompts()
            result = await client.call_tool("review_project", {"root": "."})
            skill_result = await client.call_tool("list_skills", {"root": "."})
            agent_result = await client.call_tool("list_agent_profiles", {"root": "."})
            graph_result = await client.call_tool("code_graph", {"root": "."})
            prompt = await client.get_prompt("build_with_agent", {"goal": "Add a readiness check"})

            assert "review_project" in {tool.name for tool in tools.tools}
            assert "build_with_agent" in {item.name for item in prompts.prompts}
            assert result.is_error is False
            assert json.loads(result.content[0].text)["project"]["technologies"] == ["Python"]
            assert skill_result.is_error is False
            assert any(
                skill["id"] == "builtin:tdd" for skill in json.loads(skill_result.content[0].text)
            )
            assert agent_result.is_error is False
            assert any(
                agent["id"] == "builtin:qa" for agent in json.loads(agent_result.content[0].text)
            )
            assert graph_result.is_error is False
            assert len(json.loads(graph_result.content[0].text)["symbols"]) == 2
            assert prompt.messages

    asyncio.run(exercise_server())
