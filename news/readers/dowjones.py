from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from news.readers.common import paragraphs_to_text


STOP_LINES = (
    "©",
    "More news from",
    "Compare charts",
    "Latest news",
)


def read(driver, article):

    title = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located(
            (
                By.CSS_SELECTOR,
                '[data-qa-id="news-description-title"]',
            )
        )
    )

    container = title.find_element(
        By.XPATH,
        "./ancestor::article[1]",
    )

    article.body = paragraphs_to_text(
        container,
        STOP_LINES,
    )

    tags = container.find_elements(
        By.CSS_SELECTOR,
        '[data-qa-id="news-tags-list"] a'
    )

    article.tags = [
        tag.text.strip()
        for tag in tags
        if tag.text.strip()
    ]

    return article

