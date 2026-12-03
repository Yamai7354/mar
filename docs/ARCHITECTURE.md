# Architecture

This document describes how Modular Agent Runtime (MAR) is put together: the
dependency direction the project instructions mandate, how the pieces in
`src/agent_runtime/` depend on each other, and the exact sequence of steps a
run goes through inside the kernel. Every diagram here is drawn from the
actual source (`kernel/runtime.py`, `tools/bus.py`, `delegation/`, and each
subpackage's `__init__.py` docstring) rather than from the design intent
alone, so it stays a reliable map of the code as it exists today.

## Design principles

- **Applications own domain behavior; the runtime owns execution mechanics.**
  Nothing in `src/agent_runtime` knows what a "character," a "coding agent,"
  or any other domain concept is.
- **The kernel depends on narrow protocols, never concrete providers.**
  `AgentRuntime` is constructed with an `AgentResolver`, an optional
  `PolicyGate`, and an optional `EventPublisher` — all `Protocol` types it
  owns itself.
- **Runs are the one execution primitive.** A top-level user request, a
  delegated subagent call, and a streamed run all go through the same
  `AgentRuntime._execute` path.
- **Policy decisions, tool calls, memory writes, and lifecycle changes stay
  explicit and observable** — every one of them publishes a `RuntimeEvent`.
- **Runtime events are diagnostics, not automatically persisted memories.**
  Turning an event into a memory candidate is a subscriber's decision,
  never automatic.
- **Optional adapters isolate external dependencies.** Only
  `adapters/kgk` may know about KGK; only `adapters/fastapi` may import
  FastAPI; only `adapters/openai_compat` speaks the OpenAI-compatible HTTP
  wire format (through `httpx`, not a vendor SDK). Every other subpackage
  works with none of them installed.

## Dependency direction

The package-boundary rule from the project instructions, as actually
enforced by the AR-020 boundary-test suite (`tests/boundary/`):

```mermaid
flowchart TD
    App["Application\n(your agents, prompts, domain rules)"]
    Runtime["Agent Runtime\n(kernel, tool bus, policy engine, event bus,\ncontext pipeline, diagnostics, delegation)"]
    Interfaces["Generic interfaces\nModelProvider · MemoryProvider · StateProvider · Tool"]

    App --> Runtime --> Interfaces

    Interfaces -. implemented by .-> KGKAdapter["adapters.kgk.KGKMemoryAdapter"]
    KGKAdapter -. wraps .-> KGK[("KGK\n(external)")]
    Interfaces -. implemented by .-> OAC["adapters.openai_compat\nOpenAICompatChatProvider /\nOpenAICompatEmbeddingProvider"]
    Interfaces -. implemented by .-> ModelAdapters["Other ModelProvider implementations\n(project-supplied)"]
    Interfaces -. implemented by .-> StateImpl["Application StateProvider\n(e.g. character mood, relationship trust)"]
    Interfaces -. implemented by .-> ToolImpl["Application / infrastructure\nTool handlers"]
```

Dependencies never point backward: `agent_runtime` never imports an
application package, and core runtime modules never import KGK, FastAPI, or
any model-vendor SDK directly — only the adapter subpackages reach external
systems, and each is the *only* module conceptually aware its external system exists.

## Package layering

Arrows point from a subpackage to what it imports. `contracts` sits at the
bottom with zero dependencies on the rest of the runtime (it depends only on
Pydantic and the standard library); everything else builds on it.

```mermaid
flowchart BT
    contracts["contracts\n(RunRequest/RunContext/RunResult/RuntimeEvent/...)"]

    events["events"] --> contracts
    kernel["kernel"] --> contracts
    agents["agents"] --> contracts
    agents --> kernel
    models["models"] --> contracts
    tools["tools"] --> contracts
    tools --> events
    tools --> kernel
    policy["policy"] --> kernel
    context["context"] --> contracts
    memory["memory"] --> contracts
    memory --> events
    state["state"] --> contracts
    hooks["hooks"] --> contracts
    budget["budget"] --> contracts
    delegation["delegation"] --> contracts
    delegation --> kernel
    delegation --> budget
    diagnostics["diagnostics"] --> contracts
    diagnostics --> events
    reference_agents["reference_agents"] --> models
    reference_agents --> tools
    reference_agents --> memory
    adaptersKgk["adapters/kgk"] --> memory
    adaptersFastapi["adapters/fastapi"] --> kernel
    adaptersFastapi --> contracts
```

Note the one deliberately asymmetric relationship: `agents.AgentRegistry`
depends on `kernel` (it satisfies the kernel's `AgentResolver` protocol),
but `kernel` never imports `agent_runtime.agents` back — that is why
registering an agent is `registry.register(...)` followed by
`AgentRuntime(agent_resolver=registry)` rather than a
`runtime.register_agent(...)` method living on `AgentRuntime` itself (see
the `AR-019` design-decision note in `src/agent_runtime/__init__.py`).

## The kernel's protocols

`AgentRuntime` itself contains no model-calling, tool-calling, or
memory-access code. It coordinates three protocols it owns, plus whatever
`AgentExecutor` an application supplies:

```mermaid
flowchart LR
    subgraph K["agent_runtime.kernel"]
        AR["AgentRuntime"]
    end

    AR -->|depends on| Resolver(("AgentResolver\nprotocol"))
    AR -->|depends on| Gate(("PolicyGate\nprotocol"))
    AR -->|depends on| Pub(("EventPublisher\nprotocol"))

    Resolver -. satisfied by .-> Registry["agents.AgentRegistry"]
    Gate -. satisfied by .-> Engine["policy.PolicyEngine"]
    Gate -. default .-> AllowAll["kernel.AllowAllPolicyGate"]
    Pub -. satisfied by .-> Bus["events.EventBus"]
    Pub -. default .-> InMemory["kernel.InMemoryEventPublisher / NullEventPublisher"]

    Registry -->|resolves agent_id to| Executor(("AgentExecutor\nprotocol"))
    Executor -. implemented by .-> Yours["your AgentExecutor\n(composes ModelProvider, ToolBus,\nMemoryGateway, ContextPipeline, PolicyEngine,\nHookDispatcher — whatever the agent needs)"]
```

Everything an `AgentExecutor` is built from — model calls, tool calls,
memory, context assembly, state, hooks — is itself another narrow
protocol/registry pair the executor composes by hand. The kernel never sees
any of that composition.

## Run lifecycle

Every call to `AgentRuntime.run(...)` or `.stream(...)` goes through the
same private `_execute` coroutine (`kernel/runtime.py`). This is the exact
step order, including every early-exit path:

```mermaid
sequenceDiagram
    participant Caller
    participant Runtime as AgentRuntime (kernel)
    participant Gate as PolicyGate
    participant Resolver as AgentResolver
    participant Executor as AgentExecutor
    participant Events as EventPublisher

    Caller->>Runtime: run(RunRequest)
    Runtime->>Runtime: build RunContext + RunBudget.from_constraints()
    Runtime->>Events: RunStarted
    Runtime->>Gate: evaluate(action="run")  — pre-run
    Gate-->>Runtime: PolicyDecision
    Runtime->>Events: PolicyEvaluated (stage=pre_run)

    alt policy denied, or cancelled before start
        Runtime->>Events: RunFailed / RunCancelled
        Runtime-->>Caller: RunResult (FAILED / CANCELLED)
    else allowed
        Runtime->>Resolver: resolve(agent_id)
        alt agent not found
            Resolver-->>Runtime: AgentNotFoundError
            Runtime->>Events: RunFailed (agent_not_found)
            Runtime-->>Caller: RunResult (FAILED)
        else resolved
            Resolver-->>Runtime: ResolvedAgent
            Runtime->>Executor: execute(context)  [asyncio.wait_for(timeout_seconds) if budgeted]
            alt timeout
                Runtime->>Events: RunFailed (timeout)
                Runtime-->>Caller: RunResult (TIMED_OUT)
            else executor raised
                Runtime->>Events: RunFailed (execution_error)
                Runtime-->>Caller: RunResult (FAILED)
            else outcome returned
                Executor-->>Runtime: ExecutionOutcome
                Runtime->>Runtime: check_budget(usage) if SUCCEEDED
                opt budget exceeded
                    Runtime->>Events: RunFailed (budget_exceeded)
                    Runtime-->>Caller: RunResult (FAILED)
                end
                Runtime->>Events: forward every inner RuntimeEvent from outcome.events
                Runtime->>Gate: evaluate(action="complete")  — post-run
                Gate-->>Runtime: PolicyDecision
                Runtime->>Events: PolicyEvaluated (stage=post_run)
                alt post-run denied
                    Runtime->>Events: RunFailed (policy_denied_post_run)
                    Runtime-->>Caller: RunResult (FAILED)
                else succeeded
                    Runtime->>Events: RunCompleted
                    Runtime-->>Caller: RunResult (SUCCEEDED)
                else outcome was FAILED/TIMED_OUT/CANCELLED
                    Runtime->>Events: RunFailed / RunCancelled
                    Runtime-->>Caller: RunResult (matching status)
                end
            end
        end
    end
```

`stream(request)` walks the identical path and yields every `RuntimeEvent`
as it's produced instead of collecting only the final `RunResult` — it is
not a second implementation, just a different way of consuming the same
generator.

## Run control: live events, commit points, sessions, blocking work

Every run is driven by its own task. `AgentRuntime.start(request)` returns a
`RunHandle` (`events()`, `result()`, `cancel()`, `wait_settled()`); `run()`
and `stream()` consume that same handle, so there is still exactly one
execution path.

The kernel attaches a `RunControl` to each run (`get_run_control(context)`,
or `current_run_control()` from any code running in the run's context,
including worker threads started through it):

| Mechanism | What it does |
|---|---|
| `emit(event_type, payload)` | Publishes and streams an event *while* the executor is still running (thread-safe). |
| `to_thread(fn, ...)` | Runs blocking work on the runtime's `blocking_executor`, copying context variables; stops waiting (raising `RunCancelledError`) if the run is cancelled before its commit phase, while still tracking the worker. |
| `run_coroutine(coro)` | From a worker thread, runs async code (e.g. a provider call) on the run's loop and waits, observing cancellation. |
| `begin_commit()` / `mark_committed()` | The commit gate. `begin_commit()` returns `False` if cancellation was already requested; after it returns `True`, deadlines, cancellation, late budget overruns, and post-run policy denials become `RunResult.warnings` instead of failures, and `RunResult.committed` is `True`. |
| `preflight_model_call()` / `record_usage()` | Budget check *before* a call starts; thread-safe usage accumulation merged into `RunResult.usage`. |

`RunCancelledError` derives from `BaseException` (like `asyncio.CancelledError`)
so application `except Exception` blocks do not swallow it.

With `AgentRuntime(serialize_sessions=True)`, runs sharing a `session_id` run
one at a time in arrival order (`RunQueued` is emitted when a run waits). A
session is released only after the previous run's blocking workers have
actually finished, so an abandoned worker can never overlap the next run.

`LoggingModelProvider` / `LoggingEmbeddingProvider` (`models/logging.py`) wrap a
provider and send a `PromptRecord` per call to an application-supplied
`PromptSink`, picking up run/session ids from `RunControl.context` when one is
active (and falling back safely when it is not).

`MeteredModelProvider` / `MeteredEmbeddingProvider` wrap any provider: they
preflight the budget, check cancellation, retry transport failures through
`RetryPolicy` (each attempt counted), record usage, and emit
`ModelRequested`/`ModelResponded`/`ModelRetried` (or the embedding pair) with
sizes and timings only.

`BackgroundRuns` (in `delegation`) starts work with an independent lifecycle
as ordinary runs, linked by `parent_run_id`, with duplicate keys, a capacity
bound, cancellation by session, `drain()`, and a record of recent outcomes.

## Tool invocation pipeline

Project rule 8 ("all tool execution goes through the Tool Bus") is
mechanical, not conventional: `ToolBus.invoke` is the *only* place
`tool.handler` is ever called anywhere in the runtime (AR-020's boundary
suite proves this by call-site count). Every call — including every
rejection — runs the same fixed pipeline and publishes both a
`ToolRequested` and a `ToolCompleted` event:

```mermaid
flowchart TD
    Start([ToolRequested published]) --> Resolve{Tool registered?}
    Resolve -- no --> R1[NOT_FOUND]
    Resolve -- yes --> Validate{Arguments valid\nagainst parameters_schema?}
    Validate -- no --> R2[INVALID_ARGUMENTS]
    Validate -- yes --> Cap{required_capability\ngranted?}
    Cap -- no --> R3[UNAUTHORIZED]
    Cap -- yes --> Policy{PolicyGate allows\naction tool:&lt;name&gt;?}
    Policy -- no --> R4[DENIED]
    Policy -- yes --> Cancel{Run cancelled?}
    Cancel -- yes --> R5[CANCELLED]
    Cancel -- no --> Budget{Under max_calls?}
    Budget -- no --> R6[BUDGET_EXCEEDED]
    Budget -- yes --> Run[await tool.handler(arguments, context)]
    Run -- exception --> R7[FAILED]
    Run -- ok --> R8[SUCCEEDED]

    R1 & R2 & R3 & R4 & R5 & R6 & R7 & R8 --> End([ToolCompleted published, ToolResult returned])
```

## Child-run delegation

Subagents are not a second execution architecture. `ChildRunDelegator`
builds a child `RunRequest` with `RunRequest.child_request()` and drives it
through the *same* `AgentRuntime.run()` as any top-level request:

```mermaid
sequenceDiagram
    participant Parent as Parent AgentExecutor
    participant Delegator as ChildRunDelegator
    participant Runtime as AgentRuntime.run
    participant Gate as PolicyGate

    Parent->>Delegator: run_child(parent_context, agent_id=..., input=...)
    Delegator->>Delegator: check_budget(child_run_count vs RunBudget.max_child_runs)
    alt budget exceeded
        Delegator-->>Parent: ChildRunOutcome (budget error, not spawned)
    else within budget
        Delegator->>Delegator: parent_request.child_request(agent_id=..., input=...)
        Delegator->>Runtime: run(child_request)  — identical kernel path, own RunContext
        Runtime-->>Delegator: RunResult (child), parent_run_id set throughout
        alt child run failed
            Delegator->>Gate: evaluate(action="child_run_failure")
            Gate-->>Delegator: contain or propagate
        end
        Delegator-->>Parent: ChildRunOutcome(result, contained)
    end
```

A grandchild run nests the same way: `RunTrace.children` (see
Diagnostics below) groups by `parent_run_id` recursively, with no
special-casing for depth.

## Diagnostics

Nothing in the runtime writes dedicated log lines for observability.
`agent_runtime.diagnostics.build_run_trace` reconstructs a `RunTrace`
entirely by replaying the `RuntimeEvent` stream every subsystem already
publishes — `ContextRequested`/`ContextAssembled`, `ToolRequested`/
`ToolCompleted`, `PolicyEvaluated`, `RunStarted`/`RunCompleted`/`RunFailed`
— into per-run timelines, matched `ComponentSpan`s, `PolicyDecisionRecord`s,
and a `children` tree by `parent_run_id`. `render_text(trace)` prints it as
an indented tree. This is why event publication is not optional plumbing:
it is the only telemetry the runtime has, by design (project rule 14 —
provenance is preserved by keeping enough metadata on every event to know
where it came from).

## Architectural boundaries (enforced, not just documented)

`tests/boundary/test_architectural_boundaries.py` (AR-020) turns the
project instructions' architectural rules into automated source scans and
call-site counts, run on every push/PR (`.github/workflows/ci.yml`):

| Rule | Enforcement |
|---|---|
| No Mina/Jade/character/coding-agent concepts in core | Source scan of every import line under `src/agent_runtime` for forbidden project-specific tokens |
| `agent_runtime.state` stays generic | Pinned exact export list — a project-specific state model can't be added silently |
| KGK is adapter-only | `kgk` forbidden as an import token everywhere outside `adapters/kgk/` |
| FastAPI is adapter-only | `fastapi`/`starlette`/`uvicorn`/`flask`/`django`/`aiohttp`/`quart` forbidden outside `adapters/fastapi/` |
| No model-vendor SDK in the runtime | `openai`/`anthropic`/`cohere`/`mistralai`/`groq`/`ollama`/`llama_cpp`/`vllm`/`transformers` forbidden everywhere except `adapters/openai_compat/` (which uses plain `httpx`) |
| All tool execution goes through the Tool Bus | `tool.handler` call-site count pinned to `tools/bus.py` only |
| Memory writes go through the gateway | `MemoryProvider.commit`/`.retrieve` call-site count pinned to `memory/gateway.py` only |
| Adapter set can't grow silently | `adapters/` subpackage set pinned to exactly `{kgk, fastapi, openai_compat}` |

If you add a new adapter, a new subpackage, or a new external dependency,
update this suite in the same change — see
[`WORKFLOWS.md`](WORKFLOWS.md#adding-a-new-adapter-safely).

## Honest gaps

Two things are intentionally left unfinished rather than faked, per the
"honest-gap" pattern this project has followed since AR-010:

- **Model usage/retry events** are emitted by `MeteredModelProvider`; a
  provider used without that wrapper still only contributes what its
  executor reports in `ExecutionOutcome.usage`.
- **In-flight provider requests** are abandoned, not aborted, when a run is
  cancelled: the run stops waiting and discards the result; whether the
  backend stops work depends on the provider adapter's transport.
- **KGK's real API shape.** `adapters.kgk.KGKClient` is still an illustrative
  placeholder `Protocol`, not a binding to KGK's API. KGK's real API now exists (`E:\ai\kgk`, `KnowledgeGraphKernel.scope(...)` / `character_runtime(...)`), but this Protocol has not been reconciled with it. MAR's main consumer, CRS (`E:\ai\crs`, which replaced APE in November 2026), does not use this adapter: it talks to KGK directly through its own `MemoryHub` and uses MAR for model calls, run control and the context pipeline.
  `examples/mina_next_integration` is a similarly illustrative stand-in for
  a real consuming project — both prove the *integration shape* works, not
  that a specific external system has been connected. See
  [`USE_CASES.md`](USE_CASES.md#character--roleplay-agent-with-persistent-memory)
  for what changes when a real KGK client exists.

## See also

- [`USE_CASES.md`](USE_CASES.md) — concrete scenarios built from these pieces.
- [`WORKFLOWS.md`](WORKFLOWS.md) — step-by-step recipes for extending the runtime.
- [`../README.md`](../README.md) — installation and the minimal usage example.
