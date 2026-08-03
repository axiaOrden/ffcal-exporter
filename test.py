from selenium import webdriver
from selenium.webdriver.chrome.options import Options

options = Options()

# DON'T run headless yet
# options.add_argument("--headless=new")

driver = webdriver.Chrome(options=options)

driver.get("https://www.forexfactory.com/calendar?week=this")

input("Press Enter after page finishes loading...")

print(driver.title)
print(driver.current_url)

driver.quit()