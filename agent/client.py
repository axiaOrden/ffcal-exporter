import base64

import requests

from .models import AgentRequest


LMSTUDIO_URL = (
    "http://127.0.0.1:1234/v1/chat/completions"
)


def analyze(
    request: AgentRequest,
):

    content = [
        {
            "type": "text",
            "text": request.user_prompt,
        }
    ]

    if request.image and request.supports_vision:

        image = base64.b64encode(
            request.image.read_bytes()
        ).decode()

        content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url":
                        "data:image/png;base64,"
                        + image
                },
            }
        )

    payload = {

        "model":
            request.model,

        "messages": [

            {
                "role": "system",
                "content": request.system_prompt,
            },

            {
                "role": "user",
                "content": content,
            },

        ],

        "temperature": 0.2,

    }

    response = requests.post(
        LMSTUDIO_URL,
        json=payload,
        timeout=300,
    )

    response = requests.post(
        LMSTUDIO_URL,
        json=payload,
        timeout=300,
    )

    print(response.status_code)
    print(response.text)

    response.raise_for_status()

    return response.json()