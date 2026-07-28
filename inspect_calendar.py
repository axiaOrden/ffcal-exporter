from selenium import webdriver
from selenium.webdriver.chrome.options import Options

options = Options()

driver = webdriver.Chrome(options=options)
driver.get("https://www.forexfactory.com/calendar?week=this")

input("Wait until calendar is loaded, then press Enter...")

html = driver.page_source

keywords = [
    "calendar__row",
    "calendar__table",
    "calendar__currency",
    "calendar__impact",
    "calendar__event",
    "calendar",
    "ff-calendar",
]

for kw in keywords:
    idx = html.find(kw)
    print(f"{kw}: {idx}")
    if idx != -1:
        start = max(0, idx - 300)
        end = idx + 800
        print("=" * 80)
        print(html[start:end])
        print("=" * 80)

driver.quit()