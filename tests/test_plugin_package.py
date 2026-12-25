import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

from agentforge import __version__

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / ".agents" / "plugins" / "agentforge-chatgpt"


def test_local_chatgpt_plugin_manifests_are_valid_and_resolve_project() -> None:
    marketplace = json.loads(
        (ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8")
    )
    plugin = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    mcp = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))

    assert marketplace["plugins"][0]["source"]["path"] == "./agentforge-chatgpt"
    assert plugin["name"] == "agentforge-chatgpt"
    assert plugin["version"] == "0.3.0"
    assert plugin["version"] == __version__
    interface = plugin["extensions"]["com.openai"]["interface"]
    assert interface["displayName"] == marketplace["plugins"][0]["interface"]["displayName"]
    assert interface["category"] == "Developer Tools"
    assert len(interface["shortDescription"]) <= 30
    assert "$schema" in plugin
    server = mcp["mcpServers"]["agentforge"]
    assert server["type"] == "stdio"
    assert (PLUGIN / server["cwd"].replace("${PLUGIN_ROOT}/", "")).resolve() == ROOT
    assert server["command"] == "uv"
    assert "agentforge-mcp" in server["args"]
    assert {"mcp", "codegraph", "postgres"} <= {
        server["args"][i + 1] for i, item in enumerate(server["args"][:-1]) if item == "--extra"
    }


def test_chatgpt_plugin_mcp_server_end_to_end(tmp_path: Path) -> None:
    manifest = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    server = manifest["mcpServers"]["agentforge"]
    root = PLUGIN.resolve()
    args = [argument.replace("${PLUGIN_ROOT}", str(root)) for argument in server["args"]]
    cwd = server["cwd"].replace("${PLUGIN_ROOT}", str(root))
    assert args[-1] == "agentforge-mcp"
    assert Path(cwd).resolve() == ROOT
    env = os.environ.copy()
    env["AGENTFORGE_ROOT"] = str(tmp_path)
    source = str(ROOT / "src")
    env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "agentforge.mcp_server"], env=env, cwd=cwd
    )
    (tmp_path / "app.py").write_text(
        "def parse(value):\n    return value.strip()\n", encoding="utf-8"
    )
    (tmp_path / "update.diff").write_text(
        "--- a/app.py\n+++ b/app.py\n@@ -1,2 +1,2 @@\n-def parse(value):\n+def parse_input(value):\n     return value.strip()\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)

    async def exercise() -> None:
        async with Client(parameters) as client:
            tools = {tool.name for tool in (await client.list_tools()).tools}
            result = await client.call_tool(
                "read_skill", {"root": ".", "skill_id": "builtin:vibe-coding/playwright"}
            )
            assert {
                "prepare_task",
                "remember_project_learning",
                "agent_workflow",
                "apply_patch",
            } <= tools
            assert result.is_error is False
            skill = json.loads(result.content[0].text)
            assert skill["category"] == "Vibe Coding"
            remembered = await client.call_tool(
                "remember_project_learning",
                {
                    "title": "Input parser rule",
                    "content": "Test input normalization before parsing it.",
                    "tags": ["parser"],
                    "root": ".",
                },
            )
            prepared = await client.call_tool(
                "prepare_task", {"goal": "test input parser", "root": "."}
            )
            workflow = await client.call_tool(
                "agent_workflow", {"goal": "test input parser", "root": "."}
            )
            assert remembered.is_error is False
            assert any(
                item["title"] == "Input parser rule"
                for item in json.loads(prepared.content[0].text)["relevant_project_memory"]
            )
            assert json.loads(workflow.content[0].text)["stages"][-1]["mode"] == "parallel"
            applied = await client.call_tool(
                "apply_patch", {"patch_file": "update.diff", "approved": True, "root": "."}
            )
            assert applied.is_error is False
            assert json.loads(applied.content[0].text)["status"] == "applied"
            assert "def parse_input" in (tmp_path / "app.py").read_text(encoding="utf-8")

    asyncio.run(exercise())
