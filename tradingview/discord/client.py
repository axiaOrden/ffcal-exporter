from copy import deepcopy
from pathlib import Path

import json
import requests


def send(
    webhook: str,
    payload: dict,
    image: str | None = None,
):

    #
    # Work on a copy so we never mutate
    # the original TradingView payload.
    #

    payload = deepcopy(payload)

    files = None

    if image:

        filename = Path(image).name

        #
        # Display screenshot inside the first embed.
        #

        if payload.get("embeds"):

            payload["embeds"][0]["image"] = {
                "url": f"attachment://{filename}"
            }

        files = {
            "file": (
                filename,
                open(image, "rb"),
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