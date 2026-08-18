import json

from .config import MODEL
from .models import AgentRequest
from .prompt import SYSTEM_PROMPT


def build_request(
    *,
    alert: dict,
    news: list,
    screenshot=None,
    model=None,
    supports_vision=False,
):

    payload = {
        "signal": alert,
        "news": news,
    }

    return AgentRequest(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        ),
        image=screenshot,
        model=model or MODEL,
        supports_vision=supports_vision,
    )
