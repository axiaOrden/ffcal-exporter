from cli import parse_args

from ffcalendar.runner import run as run_calendar
from news.runner import run as run_news


def main():

    args = parse_args()

    if args.command == "calendar":

        run_calendar(args)

    elif args.command == "news":

        run_news(args)


if __name__ == "__main__":
    main()