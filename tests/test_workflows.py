from agentforge.workflows import plan_agent_workflow


def test_workflow_groups_independent_review_roles_into_parallel_stages(tmp_path) -> None:
    workflow = plan_agent_workflow("review API security and tests", tmp_path)

    stages = {stage["id"]: stage for stage in workflow["stages"]}
    roles = {role["role_id"]: role for role in workflow["roles"]}

    assert stages["analysis"]["mode"] == "parallel"
    assert stages["implementation"]["depends_on"] == ["analysis"]
    assert stages["review"]["mode"] == "parallel"
    assert stages["review"]["depends_on"] == ["implementation"]
    assert roles["implementer"]["depends_on"] == stages["analysis"]["role_steps"]
    assert {"qa-review", "security-review"} <= set(roles)
    assert workflow["spawns_agents"] is False


def test_simple_workflow_still_has_implementation_and_qa_stages(tmp_path) -> None:
    workflow = plan_agent_workflow("add a small settings page", tmp_path)

    assert [stage["id"] for stage in workflow["stages"]] == ["implementation", "review"]
    assert workflow["roles"][-1]["profile_id"] == "builtin:qa"
