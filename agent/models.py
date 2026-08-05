from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class AgentRequest:

    system_prompt: str

    user_prompt: str

    image: Path | None = None

    model: str = "fabliq-8b-agent"

    supports_vision: bool = False


@dataclass(slots=True)
class AgentResponse:

    raw: str

    analysis: dict