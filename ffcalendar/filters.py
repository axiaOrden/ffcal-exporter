from .config import FILTER


def filter_events(events):

    currencies = FILTER["currency"]
    impacts = FILTER["impact"]

    return [
        e
        for e in events
        if e.currency in currencies
        and e.impact in impacts
    ]