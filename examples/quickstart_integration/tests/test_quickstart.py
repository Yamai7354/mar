"""Tests for the minimal drop-in integration proof (AR-019) -- deliberately
NOT part of agent_runtime's own ``tests/`` tree (run explicitly:
``pytest examples/quickstart_integration/tests -q``).
"""

from __future__ import annotations

from pathlib import Path

from agent_runtime.contracts import RunRequest, RunStatus

from quickstart_app.app import build_quickstart_runtime, run_example


async def test_the_documented_developer_experience_runs_successfully():
    """The exact top-level import + configure + register + run shape the
    README and the ticket's own pseudocode describe."""
    from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest as TopLevelRunRequest
    from quickstart_app.agent import QuickstartAgentExecutor
    from quickstart_app.model_provider import UppercaseModelProvider
    from quickstart_app.tools import make_reverse_text_tool
    from agent_runtime.tools import ToolBus, ToolRegistry

    tool_registry = ToolRegistry()
    tool_registry.register(make_reverse_text_tool())
    tool_bus = ToolBus(registry=tool_registry)
    executor = QuickstartAgentExecutor(tool_bus=tool_bus, model=UppercaseModelProvider())

    registry = AgentRegistry()
    registry.register(AgentDefinition(id="quickstart-agent", execution_strategy=executor))
    runtime = AgentRuntime(agent_resolver=registry)

    result = await runtime.run(TopLevelRunRequest(agent_id="quickstart-agent", input="hi"))
    assert result.status == RunStatus.SUCCEEDED
    assert result.output == "IH"  # reversed then upper-cased


async def test_run_example_helper_works_end_to_end():
    output = await run_example()
    assert output == "EMITNUR TNEGA OLLEH"


async def test_tool_actually_ran_through_the_tool_bus_not_bypassed():
    """If the tool never ran, the output would just be the upper-cased
    original input rather than the upper-cased *reversed* input."""
    runtime = build_quickstart_runtime()
    result = await runtime.run(RunRequest(agent_id="quickstart-agent", input="abc"))
    assert result.status == RunStatus.SUCCEEDED
    assert result.output == "CBA"


async def test_optional_memory_provider_is_genuinely_optional():
    runtime_with_memory = build_quickstart_runtime(with_memory=True)
    runtime_without_memory = build_quickstart_runtime(with_memory=False)

    result_with = await runtime_with_memory.run(RunRequest(agent_id="quickstart-agent", input="x"))
    result_without = await runtime_without_memory.run(RunRequest(agent_id="quickstart-agent", input="x"))

    assert result_with.status == RunStatus.SUCCEEDED
    assert result_without.status == RunStatus.SUCCEEDED
    assert result_with.output == result_without.output  # memory is observability, not behavior


def test_no_runtime_source_files_are_copied_into_this_project():
    """Structural proof: agent_runtime's installed location and this
    project's own source tree share no path relationship, and no file
    under quickstart_app/ shares a name with a file under src/agent_runtime
    (a much narrower, less error-prone check than diffing full contents)."""
    import agent_runtime

    installed_root = Path(agent_runtime.__file__).resolve().parent
    quickstart_root = Path(__file__).resolve().parent.parent / "quickstart_app"

    assert quickstart_root.is_dir()
    assert installed_root != quickstart_root
    assert installed_root not in quickstart_root.parents
    assert quickstart_root not in installed_root.parents

    installed_filenames = {path.name for path in installed_root.rglob("*.py")}
    quickstart_filenames = {path.name for path in quickstart_root.rglob("*.py")}
    # __init__.py is expected in both -- every package has one. Anything
    # else in common would be suspicious (a copied module).
    overlap = (installed_filenames & quickstart_filenames) - {"__init__.py"}
    assert not overlap, f"quickstart_app appears to contain copied runtime source files: {overlap}"
