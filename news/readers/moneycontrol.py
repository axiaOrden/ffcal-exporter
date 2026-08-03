from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def read(driver, article):

    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located(
            (
                By.CSS_SELECTOR,
                '[data-qa-id="news-story-content"]',
            )
        )
    )

    container = driver.find_element(
        By.CSS_SELECTOR,
        '[data-qa-id="news-story-content"]',
    )

    article.body = container.text

    return article