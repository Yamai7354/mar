# Modular Agent Runtime (MAR)

[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)]()
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

MAR is reusable, project-agnostic execution infrastructure for AI applications. It owns the mechanics of running agents while leaving domain behavior to the applications that consume it.

The runtime provides typed contracts and extension points for orchestration, model routing, tools, policy, context assembly, memory, state, lifecycle hooks, delegation, diagnostics, budgets, retries, cancellation, and optional HTTP integration.

## Design principles

- Applications own domain behavior; the runtime owns execution mechanics.
- The kernel depends on narrow protocols instead of concrete providers.
- Agent runs are the fundamental execution primitive, including delegated child runs.
- Policy decisions, tool calls, memory writes, and lifecycle changes remain explicit and observable.
- Runtime events are diagnostics, not automatically persisted memories.
- Optional adapters isolate dependencies on external frameworks and services.

## Package layout

```text
src/agent_runtime/
    contracts/         Run requests, contexts, results, errors, and usage
    kernel/            Run, stream, cancellation, and execution lifecycle
    agents/            Agent definitions and registry
    events/            Runtime event catalog and event bus
    models/            Model provider protocol and registry
    tools/             Tool contracts and tool bus
    policy/            Capabilities, policies, and policy evaluation
    context/           Ordered context-provider pipeline
    memory/            Memory provider interface and explicit gateway
    state/             Session-scoped state-provider abstraction
    hooks/             Lifecycle hook registry and dispatcher
    budget/            Limits, retries, cancellation, and timeouts
    delegation/        Parent/child run execution
    diagnostics/       Event-backed traces and summaries
    reference_agents/  Small reusable example agents
    adapters/          Optional FastAPI, KGK (placeholder) and OpenAI-compatible HTTP integrations
```

## Installation

MAR requires Python 3.11 or newer.

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -e ".[dev]"
```

Install the optional FastAPI adapter dependencies with:

```bash
pip install -e ".[fastapi]"
```

Install the OpenAI-compatible HTTP adapter (`OpenAICompatChatProvider`,
`OpenAICompatEmbeddingProvider`, for LM Studio, vLLM and similar servers) with:

```bash
pip install -e ".[openai_compat]"
```

`local_endpoint()` accepts only `http://` URLs on loopback, private or Tailscale
(`100.64.0.0/10`) addresses unless an endpoint is explicitly allowed, and rejects
credentials, queries and fragments in the URL.

## Minimal usage

```python
from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest

registry = AgentRegistry()
registry.register(
    AgentDefinition(
        id="my-agent",
        execution_strategy=my_executor,
    )
)

runtime = AgentRuntime(agent_resolver=registry)
result = await runtime.run(
    RunRequest(agent_id="my-agent", input="hello")
)
```

`my_executor` is any implementation of the runtime's agent-executor contract.

For applications with durable side effects, blocking domain code, or live
progress, see "Run control" in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md):
`AgentRuntime.start()` handles, live events, the commit gate
(`RunControl.begin_commit()`), per-session serialization, metered providers,
`LoggingModelProvider` / `LoggingEmbeddingProvider` with a `PromptSink` for
prompt auditing, and `BackgroundRuns`. It can be composed from a model provider, tool bus, memory gateway, context providers, policies, state providers, and hooks without adding application-specific behavior to the kernel.

A complete runnable consumer lives in [`examples/quickstart_integration`](examples/quickstart_integration).
The main real consumer is CRS (`E:\ai\crs`, the character runtime that replaced APE),
which uses MAR for model calls, run control and context assembly.

## Verification

Run the runtime test suite:

```bash
python -m pytest -q
```

Run the independent quickstart integration proof:

```bash
python -m pytest examples/quickstart_integration/tests -q
```

## License

Licensed under the [Apache License 2.0](LICENSE).
