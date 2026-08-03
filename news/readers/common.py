from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement


def paragraphs_to_text(
    source: WebElement | list[WebElement],
    stop_lines: tuple[str, ...] = (),
    skip_author: bool = False,
) -> str:

    if isinstance(source, WebElement):
        paragraphs = source.find_elements(
            By.TAG_NAME,
            "p",
        )
    else:
        paragraphs = source

    body: list[str] = []

    for paragraph in paragraphs:

        text = paragraph.text.strip()

        if not text:
            continue

        if skip_author and text.startswith("By "):
            continue

        if any(
            text.startswith(line)
            for line in stop_lines
        ):
            break

        body.append(text)

    return "\n\n".join(body)