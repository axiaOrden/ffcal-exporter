from cli import parse_args

from ffcalendar.runner import run as run_calendar
from tradingview.news.runner import run as run_news
# Unimplemented, yet
# from tradingview.chart.runner import run as run_chart 


def main():

    args = parse_args()

    if args.command == "calendar":

        run_calendar(args)

    elif args.command == "news":

        run_news(args)


if __name__ == "__main__":
    main()