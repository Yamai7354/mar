"""ModelRegistry — resolves a model id to a ModelProvider (AR-005).

A plain, project-agnostic lookup: ``AgentDefinition.model`` (AR-003) names
an id here, and whatever calls a model asks this registry for the provider
behind that id — there is no branching on which vendor backs a given id
anywhere in core runtime code (project rule 9).
"""

from __future__ import annotations

from agent_runtime.models.provider import ModelProvider


class ModelNotFoundError(LookupError):
    """Raised when a model_id has no registered provider."""

    def __init__(self, model_id: str) -> None:
        super().__init__(f"No model provider registered for model_id={model_id!r}")
        self.model_id = model_id


class DuplicateModelError(ValueError):
    """Raised when registering a model_id that is already registered (and replace=False)."""

    def __init__(self, model_id: str) -> None:
        super().__init__(f"model_id={model_id!r} is already registered.")
        self.model_id = model_id


class ModelRegistry:
    """Holds ``ModelProvider``s keyed by model_id and resolves them by id."""

    def __init__(self) -> None:
        self._providers: dict[str, ModelProvider] = {}

    def register(self, model_id: str, provider: ModelProvider, *, replace: bool = False) -> None:
        """Register ``provider`` under ``model_id``.

        Raises ``ValueError`` for an empty id, ``TypeError`` if ``provider``
        doesn't structurally satisfy ``ModelProvider``, or
        ``DuplicateModelError`` if the id is already registered and
        ``replace`` is False.
        """
        if not model_id or not model_id.strip():
            raise ValueError("model_id must be a non-empty string.")
        if not isinstance(provider, ModelProvider):
            raise TypeError(
                f"provider for model_id={model_id!r} must implement ModelProvider "
                "(a `capabilities` property and an async generate(request) method)."
            )
        if not replace and model_id in self._providers:
            raise DuplicateModelError(model_id)
        self._providers[model_id] = provider

    def unregister(self, model_id: str) -> None:
        """Remove a provider if present; a no-op if it wasn't registered."""
        self._providers.pop(model_id, None)

    def get(self, model_id: str) -> ModelProvider:
        """Return the registered provider for ``model_id``, or raise ``ModelNotFoundError``."""
        try:
            return self._providers[model_id]
        except KeyError:
            raise ModelNotFoundError(model_id) from None

    def list_model_ids(self) -> tuple[str, ...]:
        """All currently registered model ids, in registration order."""
        return tuple(self._providers.keys())

    def __contains__(self, model_id: str) -> bool:
        return model_id in self._providers

    def __len__(self) -> int:
        return len(self._providers)
