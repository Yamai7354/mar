"""Tests for RuntimeState and its RunContext helpers (AR-011)."""

from __future__ import annotations

import pytest

from agent_runtime.state import RuntimeState, get_runtime_state, with_runtime_state
from state_doubles import make_context


def test_defaults():
    state = RuntimeState()
    assert state.step == 0
    assert state.retries == 0
    assert state.tool_call_count == 0
    assert state.model_call_count == 0
    assert state.token_count == 0
    assert state.child_run_count == 0
    assert state.cancelled is False


def test_advance_step_returns_new_copy_without_mutating_original():
    original = RuntimeState()
    advanced = original.advance_step()
    assert advanced.step == 1
    assert original.step == 0


def test_record_retry():
    state = RuntimeState().record_retry().record_retry()
    assert state.retries == 2


def test_record_tool_call():
    state = RuntimeState().record_tool_call()
    assert state.tool_call_count == 1


def test_record_model_call_accumulates_tokens():
    state = RuntimeState().record_model_call(tokens=10).record_model_call(tokens=5)
    assert state.model_call_count == 2
    assert state.token_count == 15


def test_record_model_call_defaults_to_zero_tokens():
    state = RuntimeState().record_model_call()
    assert state.model_call_count == 1
    assert state.token_count == 0


def test_record_child_run():
    state = RuntimeState().record_child_run().record_child_run()
    assert state.child_run_count == 2


def test_mark_cancelled():
    state = RuntimeState().mark_cancelled()
    assert state.cancelled is True


def test_mark_cancelled_is_idempotent_and_returns_same_instance_if_already_cancelled():
    state = RuntimeState().mark_cancelled()
    again = state.mark_cancelled()
    assert again is state


def test_is_frozen():
    state = RuntimeState()
    with pytest.raises(Exception):
        state.step = 5  # type: ignore[misc]


def test_get_runtime_state_defaults_to_a_fresh_state_when_absent():
    context = make_context()
    state = get_runtime_state(context)
    assert state == RuntimeState()


def test_with_runtime_state_attaches_and_get_runtime_state_retrieves_it():
    context = make_context()
    updated_state = RuntimeState().advance_step().record_tool_call()

    new_context = with_runtime_state(context, updated_state)

    assert get_runtime_state(new_context) == updated_state
    # original context is untouched
    assert get_runtime_state(context) == RuntimeState()
