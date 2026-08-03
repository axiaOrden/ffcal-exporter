from cli import parse_args
from exporter import export_ics
from filters import filter_events
from parser import parse_calendar
from browser import (
    create_driver,
    open_calendar,
    wait_until_loaded,
)


MIN_EVENTS = 5


def main():

    source = parse_args()

    driver = create_driver()

    try:
        open_calendar(driver, source.url)

        if source.interactive:
            input(
                "Scroll until all events are loaded, then press Enter..."
            )
        else:
            wait_until_loaded(driver)

        events = parse_calendar(driver)
        events = filter_events(events)

    finally:
        driver.quit()

    if len(events) < MIN_EVENTS:
        print(
            f"Only {len(events)} events found. Export skipped."
        )
        return

    output_file = export_ics(events, source.filename)

    print(f"Exported {len(events)} events.")
    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()