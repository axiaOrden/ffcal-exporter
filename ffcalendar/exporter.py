from datetime import datetime, timedelta
from uuid import uuid4
from pathlib import Path


MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}


def _parse_datetime(event, year=2026):
    """
    Convert:
        date = 'Aug 7'
        time = '1:30pm'

    into a datetime object.

    Returns None for non-specific times.
    """

    time = event.time.strip().lower()

    # Skip events without an exact time
    if (
        "day" in time
        or "tentative" in time
        or "-" in time
    ):
        return None

    month_name, day = event.date.split()

    month = MONTHS[month_name]
    day = int(day)

    dt = datetime.strptime(
        f"{year}-{month:02d}-{day:02d} {time}",
        "%Y-%m-%d %I:%M%p",
    )

    return dt




def export_ics(events, filename):

    output_dir = Path("exports")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / filename

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ForexFactory Scraper//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:ForexFactory Economic Calendar",
    ]

    now = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

    for event in events:

        start = _parse_datetime(event)

        if start is None:
            continue

        end = start + timedelta(minutes=30)

        description = (
            f"Currency: {event.currency}\\n"
            f"Impact: {event.impact}\\n"
            f"Forecast: {event.forecast or '-'}\\n"
            f"Previous: {event.previous or '-'}\\n"
            f"Actual: {event.actual or '-'}"
        )

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uuid4()}",
            f"DTSTAMP:{now}",
            f"DTSTART:{start:%Y%m%dT%H%M%S}",
            f"DTEND:{end:%Y%m%dT%H%M%S}",
            f"SUMMARY:[{event.currency}] [{event.impact}] {event.title}",
            f"DESCRIPTION:{description}",
            "STATUS:CONFIRMED",
            "TRANSP:OPAQUE",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")

    output_file.write_text(
        "\r\n".join(lines),
        encoding="utf-8",
        newline="",
    )

    return output_file
