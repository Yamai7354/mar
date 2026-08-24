"""Agent Runtime: reusable, project-agnostic execution infrastructure for AI applications.

This is the package's packaging-layer surface (AR-019): the small set of
names a consuming project actually needs for the common "configure a
model provider, an agent, a tool, run it" path, without reaching into any
subpackage directly. Everything below is a straight re-export -- nothing
here duplicates or wraps runtime behavior; complex internals stay inside
``agent_runtime.kernel``/``agent_runtime.agents``/etc. exactly as before.

**Design decision, not the originally-sketched shape**: an earlier version
of this docstring anticipated a ``runtime.register_agent(...)`` convenience
method landing on ``AgentRuntime`` itself at this ticket. That would
require ``agent_runtime.kernel`` to import ``agent_runtime.agents`` (to
know an ``AgentDefinition``/``AgentRegistry`` exists), which directly
violates the dependency direction ``agents/registry.py`` itself documents
("the kernel never imports ``agent_runtime.agents``") and project rule 2
(protocols and adapters over direct dependencies) -- the kernel already
depends only on the small ``AgentResolver`` protocol it owns, and
``AgentRegistry`` satisfies that protocol from the *other* side, the same
direction every other subsystem (``ToolBus``, ``PolicyEngine``, ...)
already follows. Rather than break that invariant for one convenience
method, this ticket instead widens *this* module's re-exports --
``AgentDefinition``, ``AgentRegistry``, and ``RunRequest`` alongside
``AgentRuntime`` -- so the natural drop-in flow becomes::

    from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest

    registry = AgentRegistry()
    registry.register(AgentDefinition(id="my-agent", execution_strategy=my_executor))
    runtime = AgentRuntime(agent_resolver=registry)

    result = await runtime.run(RunRequest(agent_id="my-agent", input="hello"))

One import line, three lines of configuration, then ``run`` -- the same
shape the ticket's own pseudocode describes, achieved without adding any
new coupling between the kernel and a concrete agent-resolution
implementation. See ``examples/quickstart_integration/`` for a complete,
runnable, from-a-clean-project version of exactly this.
"""

from agent_runtime.agents import AgentDefinition, AgentRegistry
from agent_runtime.contracts import RunRequest
from agent_runtime.kernel import AgentRuntime

__version__ = "0.1.0"

__all__ = ["AgentDefinition", "AgentRegistry", "AgentRuntime", "RunRequest", "__version__"]
