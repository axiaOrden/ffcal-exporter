from selenium import webdriver
from selenium.webdriver.common.by import By

driver = webdriver.Chrome()

driver.get("https://www.forexfactory.com/calendar?week=this")

input("Wait until page is loaded then press Enter...")

rows = driver.find_elements(By.CSS_SELECTOR, "tr.calendar__row[data-event-id]")

print(f"Found {len(rows)} economic events\n")

first = rows[0]

print("Event ID :", first.get_attribute("data-event-id"))

for cell in first.find_elements(By.CSS_SELECTOR, "td"):
    print(cell.get_attribute("class"))
    print(repr(cell.text))
    print("-" * 40)



impact_cell = first.find_element(By.CSS_SELECTOR, "td.calendar__impact")

print(impact_cell.get_attribute("innerHTML"))


driver.quit()
