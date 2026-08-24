# AR-019 — Package and Drop-In Integration Validation

A deliberately *minimal* drop-in integration proof showing the smallest
real end-to-end path through `agent_runtime` — one model
provider, one tool, one agent, an optional memory provider — using only
the package's public top-level import surface, with **no runtime source
files copied into this project**.

## Setup

From the repository root, with the runtime's own virtual environment
active (or any virtual environment with `agent_runtime` installed):

```bash
# from the repo root -- installs agent_runtime as a regular editable package
pip install -e ".[dev]"

# run the quickstart directly
cd examples/quickstart_integration
PYTHONPATH=. python quickstart_app/app.py
# -> EMITNUR TNEGA OLLEH  (the reverse_text tool reverses the input,
#    then the model provider upper-cases it)

# or run its own test suite (kept out of agent_runtime's own `tests/`
# tree -- see below)
cd ../..
python -m pytest examples/quickstart_integration/tests -q
```

A real external project would instead depend on a published
`agent-runtime` package (`pip install agent-runtime`) the same way it
depends on any other library — nothing about the code in
`quickstart_app/` is specific to this being an editable, in-repo install.

## The developer experience this proves

```python
from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest

registry = AgentRegistry()
registry.register(AgentDefinition(id="quickstart-agent", execution_strategy=my_executor))
runtime = AgentRuntime(agent_resolver=registry)

result = await runtime.run(RunRequest(agent_id="quickstart-agent", input="hello agent runtime"))
```

One import line, three lines of configuration, then `run`. See the main
package README's AR-019 section for why this is `registry.register(...)`
rather than a `runtime.register_agent(...)` method directly on
`AgentRuntime` — a deliberate design decision to preserve the kernel's
dependency direction (`agent_runtime.kernel` never imports
`agent_runtime.agents`).

## What's configured

| Ticket's requirement | Where |
|---|---|
| One model provider | `quickstart_app/model_provider.py` — `UppercaseModelProvider` |
| One tool | `quickstart_app/tools.py` — `reverse_text`, called only through a `ToolBus` |
| One agent | `quickstart_app/agent.py` + `app.py` — `QuickstartAgentExecutor`, registered as `quickstart-agent` |
| Optional memory provider | `app.py`'s `build_quickstart_runtime(with_memory=...)` — `InMemoryMemoryProvider` behind a `MemoryGateway` |

## Why this lives outside `agent_runtime`

- Not part of the installable `agent_runtime` package — `pyproject.toml`'s
  `[tool.hatch.build.targets.wheel]` only packages `src/agent_runtime`.
- Its `tests/` are not part of `agent_runtime`'s own suite —
  `pytest.ini_options.testpaths = ["tests"]` means a plain `pytest` run
  from the repo root never touches this directory.
- `quickstart_app/` contains no file that also exists under
  `src/agent_runtime` — `tests/test_quickstart.py` checks this directly, by
  confirming `agent_runtime`'s installed location sits outside this
  directory's own tree and vice versa.
