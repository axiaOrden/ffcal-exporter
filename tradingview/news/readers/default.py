from selenium.webdriver.common.by import By

LOCKED_PATTERNS = (
    "Read the full article",
    "Get unlimited access",
    "Keep reading",
    "Start a free trial",
)


def read(driver, article):

    raw = driver.find_element(By.TAG_NAME, "body").text

    article.raw_text = raw

    article.locked = any(
        p in raw
        for p in LOCKED_PATTERNS
    )

    if article.locked:
        return article

    article.body = raw
    return article