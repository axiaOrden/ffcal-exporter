from selenium.webdriver.common.by import By

from .models import CalendarEvent


IMPACT_MAP = {
    "High Impact Expected": "HIGH",
    "Medium Impact Expected": "MEDIUM",
    "Low Impact Expected": "LOW",
    "Non-Economic": "NONE",
}


def _text(parent, selector):
    """Safely return the text from a CSS selector."""
    try:
        text = parent.find_element(By.CSS_SELECTOR, selector).text
        return " ".join(text.split())
    except Exception:
        return ""


def _impact(parent):
    """Return normalized impact level."""
    try:
        title = (
            parent.find_element(
                By.CSS_SELECTOR,
                "td.calendar__impact span"
            )
            .get_attribute("title")
            .strip()
        )

        return IMPACT_MAP.get(title, title)

    except Exception:
        return ""

def load_entire_calendar(driver):

    previous_count = 0

    while True:

        rows = driver.find_elements(
            By.CSS_SELECTOR,
            "tr.calendar__row[data-event-id]"
        )

        current_count = len(rows)

        if current_count == previous_count:
            break

        previous_count = current_count

        driver.execute_script(
            "window.scrollTo(0, document.body.scrollHeight);"
        )

        time.sleep(1)

def parse_calendar(driver):

    rows = driver.find_elements(
        By.CSS_SELECTOR,
        "tr.calendar__row[data-event-id]"
    )

    events = []

    current_date = ""
    current_time = ""

    for row in rows:

        date = _text(row, "td.calendar__date")
        if date:
            current_date = date

        time = _text(row, "td.calendar__time")
        if time:
            current_time = time

        # Split "Mon Jul 27" into:
        # day = "Mon"
        # date = "Jul 27"
        parts = current_date.split(maxsplit=1)

        day = parts[0] if parts else ""
        date = parts[1] if len(parts) > 1 else ""

        events.append(
            CalendarEvent(
                event_id=int(row.get_attribute("data-event-id")),

                day=day,
                date=date,
                time=current_time,

                currency=_text(row, "td.calendar__currency"),
                impact=_impact(row),

                title=_text(row, "td.calendar__event"),

                actual=_text(row, "td.calendar__actual"),
                forecast=_text(row, "td.calendar__forecast"),
                previous=_text(row, "td.calendar__previous"),
            )
        )

    return events