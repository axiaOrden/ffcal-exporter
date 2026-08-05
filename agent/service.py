from .builder import build_request
from .client import analyze
from .parser import parse_response


def analyze_signal(
    *,
    alert,
    news,
    screenshot=None,
):

    request = build_request(
        alert=alert,
        news=news,
        screenshot=screenshot,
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