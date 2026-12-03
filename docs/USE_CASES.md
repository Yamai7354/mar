# Use Cases

Concrete scenarios MAR is built to support, in increasing order of how much
of the runtime they exercise. Each one names the extension points it uses,
sketches the composition, and points at a real, runnable example in this
repository where one exists. None of these require touching
`src/agent_runtime` itself — they are all composition, exactly as the
package-boundary rule requires.

## Minimal single-tool agent

**Scenario:** the smallest real path through the runtime — one model
provider, one tool, one agent — for a new project's first integration, or
for a CI smoke test that the runtime is wired correctly.

**Extension points:** `ModelProvider`, `Tool` + `ToolBus`, `AgentExecutor`,
`AgentDefinition` + `AgentRegistry`.

```python
from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest
from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry

# 1. a tool, invoked only through the bus
def reverse_text(arguments, context):
    return arguments["text"][::-1]

registry = ToolRegistry()
registry.register(Tool(name="reverse_text", handler=reverse_text, parameters_schema={
    "required": ["text"], "properties": {"text": {"type": "string"}},
}))
bus = ToolBus(registry=registry)

# 2. an executor composing the tool bus with a model provider
class MyExecutor:
    async def execute(self, context):
        result = await bus.invoke(ToolCall(tool_name="reverse_text", arguments={"text": context.request.input}), context=context)
        ...  # build an ExecutionOutcome from result

# 3. register and run
registry_a = AgentRegistry()
registry_a.register(AgentDefinition(id="my-agent", execution_strategy=MyExecutor()))
runtime = AgentRuntime(agent_resolver=registry_a)
result = await runtime.run(RunRequest(agent_id="my-agent", input="hello agent runtime"))
```

**Real example:** [`examples/quickstart_integration`](../examples/quickstart_integration) —
a complete, runnable version of exactly this (`UppercaseModelProvider` +
`reverse_text` tool + `QuickstartAgentExecutor`), with its own test suite.

## HTTP-exposed agent service

**Scenario:** put an already-configured `AgentRuntime` behind HTTP so a web
frontend, another service, or a chat UI can call it — without teaching the
runtime anything about HTTP, and without giving up the ability to run the
same agents from a CLI or a test in-process.

**Extension points:** `adapters.fastapi.create_runtime_router`.

```python
from fastapi import FastAPI
from agent_runtime.adapters.fastapi import create_runtime_router

app = FastAPI()
app.include_router(create_runtime_router(runtime=runtime, event_source=event_bus))
# -> GET  /health
# -> POST /runs                 (blocking run, returns RunResult)
# -> POST /runs/stream           (Server-Sent Events of RuntimeEvent)
# -> POST /runs/{run_id}/cancel
# -> GET  /runs/{run_id}/diagnostics   (only when event_source is given)
```

`create_runtime_router` returns a plain `APIRouter` — it never constructs
its own `FastAPI()` app, so it mounts alongside your application's other
routes, auth middleware, and versioning. Every route re-encodes
`runtime.run()`/`runtime.stream()`/`runtime.cancel()` directly; there is no
parallel HTTP-specific execution logic to keep in sync with the kernel.
Everything else in the runtime works with `fastapi` uninstalled — only
`pip install agent-runtime[fastapi]` needs it.

## Character / roleplay agent with persistent memory

**Scenario:** a project like Mina or Jade that needs character identity,
relationship/behavior state that persists across turns, canon-consistency
rules, and long-term memory backed by an external store (KGK) — built
entirely without adding a single character concept to the runtime.

**Extension points:** `ContextProvider` (character identity),
`StateProvider` (relationship/behavior tracking — two independent trackers
on the same generic seam), `Policy` (canon rules), `MemoryProvider` via
`adapters.kgk.KGKMemoryAdapter`, project-specific `Hook`s, a
character-flavored `ModelProvider`.

```python
from agent_runtime.adapters.kgk import KGKMemoryAdapter
from agent_runtime.memory import MemoryGateway, MemoryProviderRegistry
from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime

memory_registry = MemoryProviderRegistry()
memory_registry.register("kgk", KGKMemoryAdapter(client=my_kgk_client))
gateway = MemoryGateway(registry=memory_registry)

registry = AgentRegistry()
registry.register(AgentDefinition(
    id="mina",
    execution_strategy=MinaAgentExecutor(model=..., memory=gateway, ...),
    model="mina-model",
    memory="kgk",
    context_providers=["character_identity"],
    policies=["canon_policy"],
    hooks=["after_run_relationship_update"],
))
runtime = AgentRuntime(agent_resolver=registry, policy_gate=policy_engine)
```

The `MemoryGateway.propose()` / `.commit()` split matters here specifically:
a character's turn can *propose* a memory candidate (e.g. "learned the
player's name") without it becoming durable, and only an explicit `.commit()`
call — gated by whatever policy the project wants — writes it through the
KGK adapter. Nothing about a run automatically becomes a memory (project
rule 13).

**Honest scope note:** [`examples/mina_next_integration`](../examples/mina_next_integration)
proves this *integration shape* works end-to-end, but its `KGKClient` and
`mina_next/` modules are illustrative stand-ins — this repo has no access
to a real KGK SDK or a real Mina Next codebase. Swap `KGKClient`'s methods
for KGK's real API once it's confirmed; the adapter boundary
(`adapters.kgk` is the only subpackage that knows KGK exists) doesn't
change either way.

**Status 2026-12-03:** KGK's real API now exists (`E:\ai\kgk`, `KnowledgeGraphKernel.scope(...)` / `character_runtime(...)`), but this Protocol has not been reconciled with it. MAR's main consumer, CRS (`E:\ai\crs`, which replaced APE in November 2026), does not use this adapter: it talks to KGK directly through its own `MemoryHub` and uses MAR for model calls, run control and the context pipeline.

## Capability-gated tool agent

**Scenario:** an agent that can call tools, but only the ones it has been
explicitly granted — e.g. a "read files" capability separate from a "write
files" capability, so a lower-trust agent configuration can't reach a
destructive tool even if it asks for it by name.

**Extension points:** `Tool.required_capability`, `ToolBus.invoke(...,
granted_capabilities=...)`, `RequireCapabilityPolicy`.

```python
from agent_runtime.tools import Tool

delete_tool = Tool(
    name="delete_file",
    handler=delete_file_handler,
    parameters_schema={"required": ["path"], "properties": {"path": {"type": "string"}}},
    required_capability="filesystem.write",
)
# ToolBus.invoke checks required_capability BEFORE consulting the policy gate —
# a tool call missing the capability fails UNAUTHORIZED and never reaches policy.
result = await bus.invoke(call, context=context, granted_capabilities=frozenset({"filesystem.read"}))
# -> UNAUTHORIZED, because "filesystem.write" was never granted
```

Capability and policy stay distinct concepts throughout (project rule 12):
a capability says what an agent *could theoretically* do; a policy decides
whether a specific call is allowed *in this context* even when the
capability is present. `RequireCapabilityPolicy` composes the two when a
project wants both checks driven from the same policy configuration.

**Real example:** `ToolAgentExecutor` in
[`src/agent_runtime/reference_agents/tool_agent.py`](../src/agent_runtime/reference_agents/tool_agent.py)
reads `context.granted_capabilities` and calls the tool bus this way.

## Memory-gated retrieval/propose/commit agent

**Scenario:** an agent that reads prior memories to inform a response, then
decides — separately from the model call itself — whether anything new is
worth remembering long-term.

**Extension points:** `MemoryGateway.retrieve()` / `.propose()` /
`.commit()`, `MemoryProviderRegistry`.

```python
retrieved = await gateway.retrieve(MemoryQuery(session_id=context.session_id, text=user_input))
# ... build a response using retrieved.candidates ...
candidate = MemoryCandidate(content="user prefers dark mode", session_id=context.session_id)
proposal = await gateway.propose(candidate)   # never touches the provider
if should_persist(proposal):
    await gateway.commit(proposal)            # the only path that writes through MemoryProvider
```

**Real example:** `MemoryAgentExecutor` in
[`src/agent_runtime/reference_agents/memory_agent.py`](../src/agent_runtime/reference_agents/memory_agent.py)
dispatches `input["action"]` across all three methods against an
`InMemoryMemoryProvider`, specifically to prove propose never stores while
commit does.

## Multi-agent delegation (planner + subagents)

**Scenario:** a planning agent that breaks a task into subtasks and runs
each through its own agent (a different model, different tools, or a
different policy), then folds the results back in — a "planner-critic"
style system, or any agent that spawns bounded subagent work.

**Extension points:** `ChildRunDelegator`, `RunRequest.child_request()`,
`RunBudget.max_child_runs`, `PolicyGate` action `"child_run_failure"`.

```python
from agent_runtime.delegation import ChildRunDelegator, as_execution_outcome

delegator = ChildRunDelegator(runtime=runtime, policy_gate=policy_engine)

async def execute(self, context):
    outcome = await delegator.run_child(context, agent_id="researcher", input=subtask)
    if outcome.contained:
        # child failed but was contained by policy — proceed without it
        ...
    else:
        return as_execution_outcome(outcome)  # propagate the child's failure as this run's own
```

Because a child run goes through the exact same `AgentRuntime.run()` path
as any top-level request, it gets its own `RunBudget`, its own policy
evaluation, and its own full event trail — nested under the parent via
`parent_run_id` — for free. A grandchild nests the same way with zero
additional code.

## Diagnostics and observability for any of the above

**Scenario:** something went wrong (or you just want to see what happened)
in a run built from any of the above compositions, and you need to inspect
what actually executed — which tools ran, what the policy engine decided,
how long each step took, and how child runs nested.

**Extension points:** `InMemoryEventPublisher.events` / `RunResult.events`,
`diagnostics.build_run_trace`, `diagnostics.render_text`.

```python
from agent_runtime.diagnostics import build_run_trace, render_text

trace = build_run_trace(result.events)   # or events collected from an EventBus subscriber
print(render_text(trace))
# RUN mina (succeeded, 3 tool calls, 1 child run)
#   context: character_identity (assembled in 2ms)
#   policy: canon_policy -> allowed
#   tool: search_notes -> succeeded
#   child: researcher (succeeded)
```

This works for every scenario above without any of them doing anything
extra — every subsystem already publishes the events `build_run_trace`
replays. See [`WORKFLOWS.md`](WORKFLOWS.md#debugging-a-run) for the
step-by-step version of this recipe.

## See also

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — the pieces these scenarios compose, and the diagrams behind them.
- [`WORKFLOWS.md`](WORKFLOWS.md) — how to build each of these pieces from scratch.
