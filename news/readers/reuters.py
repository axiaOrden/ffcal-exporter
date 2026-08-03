from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from news.readers.common import paragraphs_to_text


def read(driver, article):

    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located(
            (
                By.CSS_SELECTOR,
                ".body-bgeA9NCs",
            )
        )
    )

    container = driver.find_element(
        By.CSS_SELECTOR,
        ".body-bgeA9NCs",
    )

    article.body = paragraphs_to_text(container)

    #
    # Optional metadata
    #

    try:
        summary = driver.find_element(
            By.CSS_SELECTOR,
            ".summary-WbDJg_kR",
        )

        points = [
            li.text.strip()
            for li in summary.find_elements(By.TAG_NAME, "li")
            if li.text.strip()
        ]

        article.metadata["key_points"] = points

    except Exception:
        pass

    try:
        author = container.find_element(
            By.XPATH,
            ".//p[1]"
        ).text.strip()

        if author.startswith("By "):
            article.author = author[3:]

    except Exception:
        pass

    try:
        tags = driver.find_elements(
            By.CSS_SELECTOR,
            '[data-qa-id="news-tags-list"] a'
        )

        article.tags = [
            t.text.strip()
            for t in tags
            if t.text.strip()
        ]

    except Exception:
        pass

    return article