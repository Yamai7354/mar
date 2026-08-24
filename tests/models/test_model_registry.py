import pytest

from agent_runtime.models import DuplicateModelError, FakeModelProvider, ModelNotFoundError, ModelRegistry


def test_register_then_get_round_trips():
    registry = ModelRegistry()
    provider = FakeModelProvider()
    registry.register("local-model", provider)

    assert registry.get("local-model") is provider
    assert "local-model" in registry
    assert len(registry) == 1


def test_get_unknown_model_raises_model_not_found_error():
    registry = ModelRegistry()
    with pytest.raises(ModelNotFoundError):
        registry.get("does-not-exist")


def test_duplicate_registration_raises_unless_replace():
    registry = ModelRegistry()
    registry.register("local-model", FakeModelProvider())

    with pytest.raises(DuplicateModelError):
        registry.register("local-model", FakeModelProvider())

    replacement = FakeModelProvider(response_prefix="v2: ")
    registry.register("local-model", replacement, replace=True)
    assert registry.get("local-model") is replacement


def test_empty_model_id_is_rejected():
    registry = ModelRegistry()
    with pytest.raises(ValueError):
        registry.register("", FakeModelProvider())


def test_provider_not_implementing_model_provider_is_rejected():
    registry = ModelRegistry()

    class NotAProvider:
        pass

    with pytest.raises(TypeError):
        registry.register("broken-model", NotAProvider())


def test_unregister_is_idempotent():
    registry = ModelRegistry()
    registry.register("local-model", FakeModelProvider())

    registry.unregister("local-model")
    assert "local-model" not in registry
    registry.unregister("local-model")  # no error on second call


def test_list_model_ids_returns_all_registered_ids():
    registry = ModelRegistry()
    registry.register("model-a", FakeModelProvider())
    registry.register("model-b", FakeModelProvider())

    assert set(registry.list_model_ids()) == {"model-a", "model-b"}
