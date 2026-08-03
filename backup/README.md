# Forex Factory Calendar Exporter

A small Python utility that exports the Forex Factory Economic Calendar to an iCalendar (`.ics`) file.

The project uses Selenium to open the Forex Factory calendar, extracts economic events, filters them, and generates an `.ics` calendar that can be imported into Google Calendar, Outlook, Thunderbird, KDE Calendar, or any application supporting the iCalendar format.

> **Status:** Work in progress. Interactive mode is currently the most reliable due to Cloudflare protection.

---

## Features

- Export today's calendar
- Export tomorrow's calendar
- Export this week
- Export next week
- Export this month
- Export next month
- Filter by currency
- Filter by impact
- Export as standard `.ics`
- Interactive and automatic modes

---

## Project Structure

```
forexfactory-scraper/
│
├── browser.py          # Selenium browser handling
├── cli.py              # Command-line interface
├── config.py           # User configuration
├── exporter.py         # ICS exporter
├── filters.py          # Event filtering
├── main.py             # Application entry point
├── models.py           # Data models
├── parser.py           # HTML parser
└── requirements.txt
```

---

## Requirements

- Python 3.11+
- Chromium
- ChromeDriver

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Arch/CachyOS:

```bash
sudo pacman -S chromium chromedriver
```

---

## Usage

### Interactive mode (recommended)

```bash
python main.py --week
```

or

```bash
python main.py --week --interactive
```

The browser will open.

1. Solve any Cloudflare challenge if presented.
2. Scroll until all events are loaded.
3. Return to the terminal.
4. Press **Enter**.
5. The calendar will be exported.

---

### Automatic mode

```bash
python main.py --week --auto
```

Automatic mode attempts to load the calendar without user interaction. It may fail if Cloudflare blocks the browser.

---

## Available Options

```
--today
--tomorrow
--week
--week-next
--month
--month-next

--interactive
--auto
```

Example:

```bash
python main.py --month --interactive
```

---

## Output

Generated calendars are written as:

```
forexfactory_YYYY-MM-DD.ics
```

or

```
forexfactory_YYYY-MM-DD_to_YYYY-MM-DD.ics
```

The files are compatible with:

- Google Calendar
- Outlook
- Thunderbird
- KDE Calendar
- GNOME Calendar
- Apple Calendar

---

## Current Limitations

Forex Factory is protected by Cloudflare.

Automatic scraping may occasionally fail due to bot detection.

Interactive mode is currently the most reliable workflow.

---

## License

MIT License.
