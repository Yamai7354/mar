"""AR-012: Lifecycle hook system.

Dynamically registered ``Hook``s fire at lifecycle points (``before_run``,
``after_run``, ``before_model``, ``after_model``, ``before_tool``,
``after_tool``, ``before_memory_commit``, ``after_memory_commit``,
``on_error``) so applications extend execution without modifying the
kernel (project rule 20). A ``HookDispatcher`` resolves named hooks
(typically from ``AgentDefinition.hooks``, AR-003) through a
``HookRegistry`` and invokes them in order, isolating each hook's own
exception rather than letting it interrupt the run.

Hooks are *not* auto-wired into the kernel, ``ToolBus``, or any other
subsystem's constructor — a composition layer (an ``AgentExecutor``, or an
application's own orchestration) calls ``HookDispatcher.dispatch(...)``
explicitly at the points it cares about. The kernel itself stays unaware
that hooks exist.
"""

from __future__ import annotations

from agent_runtime.hooks.dispatcher import HookDispatcher
from agent_runtime.hooks.hook import Hook, HookErrorHandler
from agent_runtime.hooks.registry import DuplicateHookError, HookNotFoundError, HookRegistry
from agent_runtime.hooks.types import HookPoint

__all__ = [
    "HookPoint",
    "Hook",
    "HookErrorHandler",
    "HookRegistry",
    "DuplicateHookError",
    "HookNotFoundError",
    "HookDispatcher",
]
