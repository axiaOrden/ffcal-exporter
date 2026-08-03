from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date, timedelta

BASE_URL = "https://www.forexfactory.com/calendar"


@dataclass(slots=True)
class CalendarSource:
    url: str
    filename: str
    interactive: bool = True


def _source(path: str, filename: str, interactive: bool) -> CalendarSource:
    return CalendarSource(
        url=f"{BASE_URL}{path}",
        filename=filename,
        interactive=interactive,
    )


def _this_week():
    start = date.today() - timedelta(days=date.today().weekday())
    end = start + timedelta(days=6)
    return start, end


def _next_week():
    start, _ = _this_week()
    start += timedelta(days=7)
    end = start + timedelta(days=6)
    return start, end


def _next_month():
    today = date.today()

    if today.month == 12:
        return today.year + 1, 1

    return today.year, today.month + 1


def parse_args():

    parser = ArgumentParser(
        prog="forexfactory-scraper",
        description="Export Forex Factory economic calendar to ICS.",
    )

    #
    # Calendar selection
    #
    calendar = parser.add_mutually_exclusive_group()

    calendar.add_argument(
        "--today",
        action="store_true",
        help="Export today's calendar.",
    )

    calendar.add_argument(
        "--tomorrow",
        action="store_true",
        help="Export tomorrow's calendar.",
    )

    calendar.add_argument(
        "--week",
        action="store_true",
        help="Export this week's calendar.",
    )

    calendar.add_argument(
        "--week-next",
        action="store_true",
        help="Export next week's calendar.",
    )

    calendar.add_argument(
        "--month",
        action="store_true",
        help="Export this month's calendar.",
    )

    calendar.add_argument(
        "--month-next",
        action="store_true",
        help="Export next month's calendar.",
    )

    #
    # Execution mode
    #
    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--interactive",
        action="store_true",
        help="Wait for manual scrolling before parsing.",
    )

    mode.add_argument(
        "--auto",
        action="store_true",
        help="Automatically load the page.",
    )

    args = parser.parse_args()

    today = date.today()

    # Default mode = interactive
    interactive = not args.auto

    #
    # Calendar selection
    #

    if args.today:
        return _source(
            "?day=today",
            f"forexfactory_{today:%Y-%m-%d}.ics",
            interactive,
        )

    if args.tomorrow:
        tomorrow = today + timedelta(days=1)

        return _source(
            "?day=tomorrow",
            f"forexfactory_{tomorrow:%Y-%m-%d}.ics",
            interactive,
        )

    if args.week:
        start, end = _this_week()

        return _source(
            "?week=this",
            f"forexfactory_{start:%Y-%m-%d}_to_{end:%Y-%m-%d}.ics",
            interactive,
        )

    if args.week_next:
        start, end = _next_week()

        return _source(
            "?week=next",
            f"forexfactory_{start:%Y-%m-%d}_to_{end:%Y-%m-%d}.ics",
            interactive,
        )

    if args.month:
        return _source(
            "?month=this",
            f"forexfactory_{today:%Y-%m}.ics",
            interactive,
        )

    if args.month_next:
        year, month = _next_month()

        return _source(
            "?month=next",
            f"forexfactory_{year:04d}-{month:02d}.ics",
            interactive,
        )

    #
    # Default: this week
    #
    start, end = _this_week()

    return _source(
        "?week=this",
        f"forexfactory_{start:%Y-%m-%d}_to_{end:%Y-%m-%d}.ics",
        interactive,
    )