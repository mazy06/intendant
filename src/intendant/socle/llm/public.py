"""API publique de la passerelle LLM, pour la racine de composition et les adaptateurs."""

from intendant.socle.llm.application.errors import PolicyUnavailableError, ProviderError
from intendant.socle.llm.application.gateway import (
    Completion,
    CompletionPausedError,
    CompletionRequest,
    LlmGateway,
    MonthlySpending,
)
from intendant.socle.llm.application.ports import LlmProvider
from intendant.socle.llm.domain.gateway import (
    BudgetExceededError,
    LlmError,
    RoutingRefusedError,
    UnitLlmPolicy,
    UnknownModelError,
)
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer

__all__ = [
    "BudgetExceededError",
    "Completion",
    "CompletionPausedError",
    "CompletionRequest",
    "LlmError",
    "LlmGateway",
    "LlmProvider",
    "MonthlySpending",
    "PolicyUnavailableError",
    "Prompt",
    "ProviderAnswer",
    "ProviderError",
    "RoutingRefusedError",
    "UnitLlmPolicy",
    "UnknownModelError",
]
