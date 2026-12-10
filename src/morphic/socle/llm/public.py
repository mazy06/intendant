"""API publique de la passerelle LLM, pour la racine de composition et les adaptateurs."""

from morphic.socle.llm.application.errors import PolicyUnavailableError, ProviderError
from morphic.socle.llm.application.gateway import (
    Completion,
    CompletionRequest,
    LlmGateway,
    MonthlySpending,
)
from morphic.socle.llm.application.ports import LlmProvider
from morphic.socle.llm.domain.gateway import (
    BudgetExceededError,
    LlmError,
    RoutingRefusedError,
    UnitLlmPolicy,
    UnknownModelError,
)
from morphic.socle.llm.domain.prompt import Prompt, ProviderAnswer

__all__ = [
    "BudgetExceededError",
    "Completion",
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
