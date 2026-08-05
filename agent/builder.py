import json

from .models import AgentRequest
from .prompt import SYSTEM_PROMPT


def build_request(
    *,
    alert: dict,
    news: list,
    screenshot=None,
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
    )
