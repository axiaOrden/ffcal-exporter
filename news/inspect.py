from pathlib import Path

from selenium.webdriver.common.by import By


def inspect_news(driver):

    Path("debug").mkdir(exist_ok=True)

    html = driver.page_source

    Path("debug/tradingview.html").write_text(
        html,
        encoding="utf-8",
    )

    print(f"HTML size: {len(html):,}")

    keywords = [
        "__NEXT_DATA__",
        "__INITIAL_STATE__",
        "graphql",
        "news",
        "article",
        "story",
        "headline",
    ]

    print()

    for kw in keywords:

        idx = html.find(kw)

        print(f"{kw:20} {idx}")

        if idx != -1:

            start = max(0, idx - 300)
            end = idx + 700

            print("=" * 80)
            print(html[start:end])
            print("=" * 80)

    print()

    anchors = driver.find_elements(By.TAG_NAME, "a")

    print(f"Total anchors: {len(anchors)}")

    for a in anchors[:100]:

        href = a.get_attribute("href")
        text = a.text.strip()

        if href and "/news/" in href:

            print()
            print(text)
            print(href)