import json
import re

from .models import AgentResponse


def _as_text(value) -> str:
    if isinstance(value, str):
        return value.strip()

    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
        return "\n".join(parts).strip()

    return ""


def _extract_content(response: dict) -> str:
    try:
        choice = response["choices"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(
            "LM Studio response does not contain a completion choice."
        ) from exc

    message = choice.get("message") or {}

    # OpenAI-compatible servers do not all expose reasoning in the same key.
    candidates = (
        message.get("content"),
        message.get("reasoning_content"),
        message.get("reasoning"),
        choice.get("text"),
    )

    for candidate in candidates:
        content = _as_text(candidate)
        if content:
            return content

    finish_reason = choice.get("finish_reason", "unknown")
    raise RuntimeError(
        "LM Studio returned an empty completion "
        f"(finish_reason={finish_reason})."
    )


def _parse_json(content: str) -> dict | None:
    candidates = [content]

    fenced = re.findall(
        r"```(?:json)?\s*(.*?)```",
        content,
        flags=re.IGNORECASE | re.DOTALL,
    )
    candidates.extend(fenced)

    start = content.find("{")
    end = content.rfind("}")
    if start != -1 and end > start:
        candidates.append(content[start:end + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate.strip())
        except (json.JSONDecodeError, TypeError):
            continue

        if isinstance(parsed, dict):
            return parsed

        return {"result": parsed}

    return None


def parse_response(
    response: dict,
):
    content = _extract_content(response)
    parsed = _parse_json(content) or {"summary": content}

    return AgentResponse(
        raw=content,
        analysis=parsed,
    )
