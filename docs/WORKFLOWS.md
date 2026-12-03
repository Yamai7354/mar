# Workflows

Step-by-step recipes for the things you'll actually do with this repository.
Each one names the file(s) you'll touch, the protocol you're implementing,
and where to register the result. None of these require editing anything
under `src/agent_runtime/kernel` — extending the runtime is additive by
design (project rule 20: lifecycle extension happens through hooks or
registered components, never kernel modification).

## Setup and running the test suite

```bash
python -m venv .venv
source .venv/bin/activate           # .venv\Scripts\activate on Windows
pip install -e ".[dev]"             # add "[fastapi]" too if you'll touch that adapter

python -m pytest -q                                     # the runtime's own suite
python -m pytest examples/quickstart_integration/tests -q   # quickstart proof
python -m pytest examples/mina_next_integration/tests -q    # Mina Next proof
```

The two `examples/` suites are deliberately outside `tests/`
(`pytest.ini_options.testpaths = ["tests"]`), so a plain `pytest` run never
touches them — run them explicitly, and run all three before calling any
change to the runtime done.

## Building and registering a new agent

1. Write an `AgentExecutor` — anything with `async def execute(self,
   context: RunContext) -> ExecutionOutcome`. Compose it from whatever
   subsystems the agent needs (a `ModelProvider`, a `ToolBus`, a
   `MemoryGateway`, a `ContextPipeline`, a `PolicyEngine`, a
   `HookDispatcher`) — the executor is where all of that composition lives,
   never the kernel.
2. Wrap it in an `AgentDefinition`, naming every component it uses by id:

   ```python
   AgentDefinition(
       id="my-agent",
       execution_strategy=my_executor,
       model="my-model",
       memory="kgk",
       tools=["search", "calculator"],
       policies=["tool_permissions"],
       hooks=["after_run_logging"],
       context_providers=["conversation_history"],
   )
   ```

3. Register it: `registry.register(definition)`.
4. Construct (or reuse) an `AgentRuntime(agent_resolver=registry, ...)` and
   call `runtime.run(RunRequest(agent_id="my-agent", input=...))`.

Never branch on `agent_id` anywhere in shared code — an agent should differ
from another only through what's assembled into its `AgentDefinition`
(project rule 5; enforced by AR-020's boundary suite via source scan).

See [`examples/quickstart_integration/quickstart_app`](../examples/quickstart_integration/quickstart_app)
for the smallest complete version of this, and
[`src/agent_runtime/reference_agents`](../src/agent_runtime/reference_agents)
for three more (echo, tool-calling, memory).

## Adding a new tool

1. Write a handler: `async def my_tool(arguments: dict, context: RunContext) -> Any`.
2. Wrap it in a `Tool`:

   ```python
   Tool(
       name="my_tool",
       handler=my_tool,
       parameters_schema={"required": ["x"], "properties": {"x": {"type": "string"}}},
       required_capability=None,  # or a capability string to gate it
   )
   ```

3. Register it in a `ToolRegistry`, and construct (or reuse) a `ToolBus`
   with that registry.
4. Call it only via `bus.invoke(ToolCall(tool_name="my_tool", arguments=...), context=context)`
   — never call `tool.handler` directly from an executor. AR-020's boundary
   suite checks this by call-site count across the whole tree.

## Adding a new model provider

1. Implement `ModelProvider` (and `StreamingModelProvider` if you need
   token streaming — it's a separate protocol, not a required method on
   every provider).
2. Register it: `model_registry.register("my-model", MyModelProvider(...))`.
3. Reference it from an `AgentDefinition.model="my-model"`, and have your
   executor resolve it from the registry (or accept it via constructor
   injection directly — either is fine; the registry exists for the case
   where an executor needs to look one up by the id an `AgentDefinition`
   names).

Core runtime code never imports a vendor SDK to do this (project rule 9) —
`FakeModelProvider` in `agent_runtime.models` is the pattern to copy for a
dependency-free provider used in tests.

## Adding a policy

1. Implement `Policy` (a single `evaluate(action, context, metadata) ->
   PolicyDecision` method, matching the kernel's own `PolicyDecision`
   contract).
2. Register it in a `PolicyRegistry`, or compose it directly into a
   `PolicyEngine`.
3. Pass the engine as `AgentRuntime(policy_gate=engine)` and/or
   `ToolBus(policy_gate=engine)` — both accept anything satisfying the same
   `PolicyGate` protocol.

Remember capability vs. policy stay separate (project rule 12):
`RequireCapabilityPolicy` is the built-in bridge when you want a policy
decision driven by whether a capability was granted.

## Adding a context provider

1. Implement `ContextProvider` (produces one or more `ContextFragment`s for
   a given `RunContext`).
2. Register it in a `ContextProviderRegistry`, and name it in the relevant
   `AgentDefinition.context_providers`.
3. From your executor, call
   `await pipeline.assemble(definition.context_providers, context=context)`
   to get back one priority-sorted, merged sequence of fragments — a
   provider's own exception propagates uncaught (it's part of the
   assembly's own correctness, not an optional side-effect).

## Wiring memory through the KGK adapter

1. Build (or obtain) something matching `adapters.kgk.KGKClient`'s Protocol
   shape — this is an illustrative placeholder, not a binding to any real
   KGK SDK release, so adjust its methods to match KGK's actual API once
   you have it in hand (the same reconciliation the KGK adapter's own
   docstring calls out). As of 2026-12-03 that reconciliation has not
   been done; CRS uses KGK directly instead of this adapter.
2. Wrap it: `KGKMemoryAdapter(client=my_kgk_client)`.
3. Register it: `memory_registry.register("kgk", adapter)`.
4. Build a `MemoryGateway(registry=memory_registry)` and use
   `.retrieve()` / `.propose()` / `.commit()` from your executor — never
   call the provider's own methods directly (AR-020 pins this by call-site
   count to `memory/gateway.py`).

`connect_via_kgk_package(**kwargs)` is the one place a real `import kgk` is
attempted, lazily, inside that function — use it once a real `kgk` package
exists in your environment instead of hand-building a client.

## Exposing a runtime over HTTP

1. `pip install -e ".[fastapi]"`.
2. `router = create_runtime_router(runtime=runtime, event_source=event_bus)`
   (`event_source` is optional — only pass something exposing `.events:
   list[RuntimeEvent]` if you want the `/runs/{run_id}/diagnostics` route).
3. `app.include_router(router)` on your own `FastAPI()` app — this module
   never constructs its own app, so prefixing, auth middleware, and
   versioning stay entirely under your control.

Everything else in the runtime keeps working with `fastapi` uninstalled;
only importing `agent_runtime.adapters.fastapi` itself requires it, and
does so with a clear `FastAPINotInstalledError` rather than a bare import
crash.

## Adding lifecycle hooks

1. Implement `Hook` — a small async callable fired at a `HookPoint`
   (`before_run`, `after_run`, `before_model`, `after_model`, `before_tool`,
   `after_tool`, `before_memory_commit`, `after_memory_commit`, `on_error`).
2. Register named hooks in a `HookRegistry`.
3. From your executor (hooks are never auto-wired into the kernel or any
   other subsystem), call
   `await dispatcher.dispatch(HookPoint.AFTER_RUN, definition.hooks, context=context, payload=...)`
   at exactly the points you care about. An unknown hook name raises
   immediately; a hook's own exception is isolated so one broken hook can't
   take down the run.

## Setting budgets, timeouts, and retry behavior

- Pass `RunRequest(constraints={"timeout_seconds": 30, "max_tool_calls": 10, "max_model_calls": 5, "max_child_runs": 2, "max_tokens": 4000})` —
  the kernel turns this into a `RunBudget` via `RunBudget.from_constraints()`
  automatically for every run.
- A run that exceeds its timeout comes back `TIMED_OUT`; a *successful*
  outcome that nonetheless exceeded a call/token/child-run limit comes back
  `FAILED` with `category="budget_exceeded"` rather than silently
  succeeding.
- For retry logic around a run (the kernel itself does not retry),
  use `RetryPolicy.should_retry(error)` / `.next_delay_seconds(attempt)` —
  it always refuses to retry `DEFAULT_NON_RETRYABLE_CATEGORIES` (policy
  denial, cancellation, validation failure) regardless of
  `RunError.retryable`.

## Debugging a run

1. Collect the run's events — `result.events` from a completed `RunResult`,
   or whatever an `EventBus`/`InMemoryEventPublisher` subscriber accumulated
   during a streamed run.
2. `trace = build_run_trace(events)` (or `build_run_traces(events)` for a
   batch covering multiple runs — it raises `AmbiguousRootRunError` rather
   than guessing if it can't tell them apart).
3. `print(render_text(trace))` for a readable indented tree, or read
   `trace.spans` / `trace.policy_decisions` / `trace.children` directly for
   programmatic inspection.

This works identically whether the run came from a top-level request or a
delegated child — `trace.children` nests automatically by `parent_run_id`.

## Adding a new adapter safely

Three adapters exist today (`kgk`, `fastapi`, `openai_compat`), and AR-020's boundary
suite pins that set explicitly — adding another requires updating the test,
not just the code:

1. Create `src/agent_runtime/adapters/<name>/`. Only this subpackage may
   import the external package/SDK.
2. Give it its own `test_<name>_boundary.py` — most adapters want the
   *inverted* boundary test shape (scan the rest of the runtime for any
   reference back to this adapter or its external system, rather than the
   usual "this subpackage doesn't import forbidden things" direction).
3. Update `tests/boundary/test_architectural_boundaries.py`'s pinned
   `adapters/` subpackage set to include the new name.
4. If the adapter needs the external package at *import* time (like
   `fastapi`), guard the import in a top-level `try/except ImportError`
   raising a clear `<Name>NotInstalledError`. If it only needs it at
   *call* time (like `kgk`), prefer dependency injection against a
   `Protocol` plus one lazy, per-call `import <package>` — see
   `adapters/kgk/adapter.py`'s `connect_via_kgk_package` for the pattern,
   and `ARCHITECTURE.md`'s "honest gaps" note on why these two adapters
   chose different shapes.
5. Add it as an optional dependency extra in `pyproject.toml`
   (`[project.optional-dependencies]`), matching the `fastapi` extra's
   shape.
6. Run the full verification suite below before calling it done.

## Full verification checklist before merging a change

```bash
python -m pytest -q                                        # 479+ tests, runtime's own suite
python -m pytest examples/quickstart_integration/tests -q   # quickstart proof (5 tests)
python -m pytest examples/mina_next_integration/tests -q    # Mina Next proof (9 tests)
ruff check src tests                                        # if ruff is installed locally
```

`.github/workflows/ci.yml` runs all three test commands on every push/PR —
check it hasn't drifted from this list if you add a fourth `examples/`
project.

## See also

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — the diagrams behind every recipe above.
- [`USE_CASES.md`](USE_CASES.md) — end-to-end scenarios these recipes assemble.
