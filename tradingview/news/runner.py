from .setup import run as setup_news
from .service import update_news
from .analysis import analyze_latest_news


def run(args):

    if args.setup:
        setup_news()
        return

    if args.analyze:
        print("=" * 80)
        print(
            f"LOCAL LLM NEWS ANALYSIS "
            f"({args.exchange.upper()}:{args.symbol.upper()})"
        )
        print("=" * 80)
        print(
            analyze_latest_news(
                symbol=args.symbol,
                exchange=args.exchange,
                limit=args.limit,
                model=args.model,
            )
        )
        return

    return update_news(
        symbol=args.symbol,
        exchange=args.exchange,
        limit=args.limit,
        attach=args.attach,
        headless=args.headless,
    )
