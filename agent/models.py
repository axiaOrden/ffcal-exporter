from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class AgentRequest:

    system_prompt: str

    user_prompt: str

    image: Path | None = None

    model: str = "lfm2.5-2.6b-sft-fable5-glint"

    supports_vision: bool = False


@dataclass(slots=True)
class AgentResponse:

    raw: str

    analysis: dict
