import json
from pathlib import Path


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
