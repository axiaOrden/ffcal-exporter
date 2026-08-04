from .setup import run as setup_news
from .service import update_news


def run(args):

    if args.setup:
        setup_news()
        return

    return update_news(
        symbol=args.symbol,
        exchange=args.exchange,
        limit=args.limit,
        attach=args.attach,
        headless=args.headless,
    )