from .builder import build_request
from .client import analyze
from .parser import parse_response


def analyze_signal(
    *,
    alert,
    news,
    screenshot=None,
    model=None,
    supports_vision=False,
):

    request = build_request(
        alert=alert,
        news=news,
        screenshot=screenshot,
        model=model,
        supports_vision=supports_vision,
    )


    print("=" * 80)
    print("USER PROMPT")
    print("=" * 80)
    print(request.user_prompt)

    response = analyze(
        request,
    )

    return parse_response(
        response,
    )
