from browser import (
    create_driver,
    open_calendar,
    wait_until_loaded,
)

from .exporter import export_ics
from .filters import filter_events
from .parser import parse_calendar


MIN_EVENTS = 5


def run(args):

    driver = create_driver(
        attach=False,
        headless=not args.interactive,
    )

    events = []

    try:

        driver.set_page_load_timeout(45)

        print(f"Opening: {args.url}")

        open_calendar(
            driver,
            args.url,
        )

        if args.interactive:

            input(
                "Scroll until all events are loaded, "
                "then press Enter..."
            )

        else:

            wait_until_loaded(driver)

        events = parse_calendar(driver)
        events = filter_events(events)

    finally:

        driver.quit()

    if len(events) < MIN_EVENTS:

        print(
            f"Only {len(events)} events found. "
            "Export skipped."
        )

        return

    output = export_ics(
        events,
        args.filename,
    )

    print(f"Exported {len(events)} events.")
    print(f"Saved to: {output}")
