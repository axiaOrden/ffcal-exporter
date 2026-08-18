from argparse import ArgumentParser
from datetime import date, timedelta

from ffcalendar.config import (
    BASE_URL,
    CALENDAR_VIEWS,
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
        description="ForexFactory calendar exporter and TradingView news extractor.",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )



    #
    # Calendar
    #

    calendar = subparsers.add_parser(
        "calendar",
        help="Export ForexFactory calendar.",
    )

    selection = calendar.add_mutually_exclusive_group()

    selection.add_argument(
        "--today",
        action="store_true",
        help="Export today's calendar.",
    )

    selection.add_argument(
        "--tomorrow",
        action="store_true",
        help="Export tomorrow's calendar.",
    )

    selection.add_argument(
        "--week",
        action="store_true",
        help="Export this week's calendar.",
    )

    selection.add_argument(
        "--next-week",
        action="store_true",
        dest="next_week",
        help="Export next week's calendar.",
    )

    selection.add_argument(
        "--month",
        action="store_true",
        help="Export this month's calendar.",
    )

    selection.add_argument(
        "--next-month",
        action="store_true",
        dest="next_month",
        help="Export next month's calendar.",
    )

    mode = calendar.add_mutually_exclusive_group()

    mode.add_argument(
        "--interactive",
        action="store_true",
        help="Wait for manual scrolling.",
    )

    mode.add_argument(
        "--auto",
        action="store_true",
        help="Automatically load the calendar.",
    )

    #
    # News
    #

    news = subparsers.add_parser(
        "news",
        help="Extract TradingView news.",
    )

    browser_mode = news.add_mutually_exclusive_group()

    browser_mode.add_argument(
        "--attach",
        action="store_true",
        help="Attach to the live Chromium session.",
    )

    browser_mode.add_argument(
        "--headless",
        action="store_true",
        help="Run using the dedicated scraper profile.",
    )

    browser_mode.add_argument(
        "--setup",
        action="store_true",
        help="Authenticate the dedicated scraper profile.",
    )


    news.add_argument(
        "symbol",
        nargs="?",
        default=None,
        help="Trading symbol.",
    )

    news.add_argument(
        "-a",
        "--analysis",
        dest="analysis_symbol",
        metavar="SYMBOL",
        help=(
            "Analyze the latest news for SYMBOL using the local "
            "LM Studio server."
        ),
    )

    news.add_argument(
        "-x",
        "--exchange",
        default="TVC",
        help="Exchange.",
    )

    news.add_argument(
        "-l",
        "--limit",
        type=int,
        default=30,
        help="Maximum number of news articles.",
    )

    news.add_argument(
        "-m",
        "--model",
        help=(
            "LM Studio model for analysis (overrides "
            "LMSTUDIO_MODEL)."
        ),
    )

    
    args = parser.parse_args()

    #
    # Calendar defaults
    #

    if args.command == "calendar":

        today = date.today()

        args.interactive = not args.auto

        if args.today:

            args.url = f"{BASE_URL}?day=today"
            args.filename = (
                f"forexfactory_{today:%Y-%m-%d}.ics"
            )

        elif args.tomorrow:

            tomorrow = today + timedelta(days=1)

            args.url = f"{BASE_URL}?day=tomorrow"
            args.filename = (
                f"forexfactory_{tomorrow:%Y-%m-%d}.ics"
            )

        elif args.next_week:

            start, end = _next_week()

            args.url = f"{BASE_URL}?week=next"
            args.filename = (
                f"forexfactory_{start:%Y-%m-%d}_to_{end:%Y-%m-%d}.ics"
            )

        elif args.month:

            args.url = f"{BASE_URL}?month=this"
            args.filename = (
                f"forexfactory_{today:%Y-%m}.ics"
            )

        elif args.next_month:

            year, month = _next_month()

            args.url = f"{BASE_URL}?month=next"
            args.filename = (
                f"forexfactory_{year:04d}-{month:02d}.ics"
            )

        else:

            start, end = _this_week()

            args.url = f"{BASE_URL}?week=this"
            args.filename = (
                f"forexfactory_{start:%Y-%m-%d}_to_{end:%Y-%m-%d}.ics"
            )

    elif args.command == "news":

        if args.limit < 1:
            parser.error("news --limit must be at least 1")

        if args.analysis_symbol and args.symbol:
            parser.error(
                "provide the symbol either positionally or with "
                "-a/--analysis, not both"
            )

        args.analyze = args.analysis_symbol is not None
        args.symbol = args.analysis_symbol or args.symbol or "GOLD"

    return args
