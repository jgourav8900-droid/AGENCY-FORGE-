import asyncio
import json
import os
from pathlib import Path
import sys

from mcp import Client, StdioServerParameters


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / ".agents" / "plugins" / "agentforge-chatgpt"


def test_local_chatgpt_plugin_manifests_are_valid_and_resolve_project() -> None:
    marketplace = json.loads((ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
    plugin = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    mcp = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))

    assert marketplace["plugins"][0]["source"]["path"] == "./agentforge-chatgpt"
    assert plugin["name"] == "agentforge-chatgpt"
    assert plugin["extensions"]["com.openai"]["requires_local_executor"] is True
    server = mcp["mcpServers"]["agentforge"]
    assert (PLUGIN / server["cwd"].replace("${PLUGIN_ROOT}/", "")).resolve() == ROOT
    assert server["command"] == "uv"
    assert "agentforge-mcp" in server["args"]
    assert {"mcp", "codegraph", "postgres"} <= {server["args"][i + 1] for i, item in enumerate(server["args"][:-1]) if item == "--extra"}


def test_chatgpt_plugin_mcp_server_smoke_test_serves_categorized_skills() -> None:
    manifest = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    server = manifest["mcpServers"]["agentforge"]
    root = PLUGIN.resolve()
    args = [argument.replace("${PLUGIN_ROOT}", str(root)) for argument in server["args"]]
    cwd = server["cwd"].replace("${PLUGIN_ROOT}", str(root))
    assert args[-1] == "agentforge-mcp"
    assert Path(cwd).resolve() == ROOT
    env = os.environ.copy()
    env["AGENTFORGE_ROOT"] = str(ROOT)
    source = str(ROOT / "src")
    env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    parameters = StdioServerParameters(command=sys.executable, args=["-m", "agentforge.mcp_server"], env=env, cwd=cwd)

    async def exercise() -> None:
        async with Client(parameters) as client:
            tools = {tool.name for tool in (await client.list_tools()).tools}
            result = await client.call_tool("read_skill", {"root": ".", "skill_id": "builtin:vibe-coding/playwright"})
            assert {"prepare_task", "remember_project_learning", "agent_workflow", "apply_patch"} <= tools
            assert result.is_error is False
            skill = json.loads(result.content[0].text)
            assert skill["category"] == "Vibe Coding"

    asyncio.run(exercise())
