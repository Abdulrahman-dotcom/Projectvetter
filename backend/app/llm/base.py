"""Provider-agnostic LLM client protocol and structured/text output results."""

from dataclasses import dataclass
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    data: T
    model: str
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass(frozen=True)
class LLMTextResult:
    text: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0


class LLMClient(Protocol):
    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        max_output_tokens: int = 2048,
    ) -> LLMResult[T]: ...

    async def generate_text(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        max_output_tokens: int = 800,
    ) -> LLMTextResult: ...
