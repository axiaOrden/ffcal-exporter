from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from news.readers.common import paragraphs_to_text


STOP_LINES = (
    "Select market data provided",
    "Select reference data provided",
    "Copyright ©",
    "More news from",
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

    article_element = title.find_element(
        By.XPATH,
        "./ancestor::article[1]",
    )

    paragraphs = article_element.find_elements(
        By.TAG_NAME,
        "p",
    )

    article.body = paragraphs_to_text(
        paragraphs,
        STOP_LINES,
    )

    if not article.body:
        article.locked = True
        article.metadata["unavailable_reason"] = (
            "article_body_not_found"
        )

    return article