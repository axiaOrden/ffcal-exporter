from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def read(driver, article):

    container = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located(
            (
                By.CSS_SELECTOR,
                '[data-qa-id="news-story-content"]',
            )
        )
    )

    article.body = container.text.strip()

    return article