from news.readers.moneycontrol import read as moneycontrol_reader
from news.readers.default import read as default_reader

READERS = {
    "Moneycontrol": moneycontrol_reader,
}


def read_article(driver, article):

    driver.get(article.url)

    reader = READERS.get(
        article.provider,
        default_reader,
    )

    return reader(driver, article)