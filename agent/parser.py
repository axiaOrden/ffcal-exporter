import json

from .models import AgentResponse


def parse_response(
    response: dict,
):

    content = response[
        "choices"
    ][0]["message"]["content"]

    try:

        parsed = json.loads(content)

    except Exception:

        parsed = {
            "summary": content,
        }

    return AgentResponse(
        raw=content,
        analysis=parsed,
    )
