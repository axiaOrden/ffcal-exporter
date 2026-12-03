from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path

import json
import requests


def send(
    webhook: str,
    payload: dict | None = None,
    image: str | None = None,
):

    if not webhook:
        raise RuntimeError(
            "DISCORD_WEBHOOK is not configured. Set it in .env or "
            "the process environment."
        )

    payload = deepcopy(payload) if payload else {}

    files = None

    if image:

        filename = Path(image).name

        #
        # If an embed exists, display the screenshot
        # inside it.
        #

        if payload.get("embeds"):

            payload["embeds"][0]["image"] = {
                "url": f"attachment://{filename}"
            }

        #
        # Otherwise send a simple image message.
        #

        elif not payload:

            payload = {
                "content": "📸 Chart Snapshot"
            }

    # The handle must stay open until requests finishes sending it,
    # and must be closed afterwards even when the upload fails.
    with ExitStack() as stack:

        if image:

            handle = stack.enter_context(
                open(image, "rb")
            )

            files = {
                "file": (
                    filename,
                    handle,
                    "image/png",
                )
            }

        response = requests.post(
            webhook,
            data={
                "payload_json": json.dumps(
                    payload,
                    ensure_ascii=False,
                )
            },
            files=files,
            timeout=60,
        )

    response.raise_for_status()

    return (
        response.json()
        if response.content
        else {}
    )