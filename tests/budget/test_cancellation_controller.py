"""Tests for CancellationController (AR-013): parent/child cancellation propagation."""

from __future__ import annotations

import asyncio

from agent_runtime.budget import CancellationController


def test_fresh_controller_is_not_cancelled():
    controller = CancellationController()
    assert controller.is_cancelled is False


def test_cancel_sets_is_cancelled():
    controller = CancellationController()
    controller.cancel()
    assert controller.is_cancelled is True


def test_controller_without_explicit_token_gets_its_own_event():
    controller = CancellationController()
    assert isinstance(controller.token, asyncio.Event)
    assert controller.token.is_set() is False


def test_controller_wraps_a_supplied_token_by_identity():
    token = asyncio.Event()
    controller = CancellationController(token=token)
    assert controller.token is token
    token.set()
    assert controller.is_cancelled is True  # reflects the shared underlying token


def test_child_sees_parent_cancellation():
    parent = CancellationController()
    child = parent.child()
    assert child.is_cancelled is False

    parent.cancel()

    assert child.is_cancelled is True


def test_child_cancellation_does_not_affect_parent():
    parent = CancellationController()
    child = parent.child()

    child.cancel()

    assert child.is_cancelled is True
    assert parent.is_cancelled is False


def test_grandchild_sees_grandparent_cancellation():
    grandparent = CancellationController()
    parent = grandparent.child()
    grandchild = parent.child()

    grandparent.cancel()

    assert grandchild.is_cancelled is True


def test_sibling_cancellation_does_not_propagate_sideways():
    parent = CancellationController()
    child_a = parent.child()
    child_b = parent.child()

    child_a.cancel()

    assert child_a.is_cancelled is True
    assert child_b.is_cancelled is False
    assert parent.is_cancelled is False
