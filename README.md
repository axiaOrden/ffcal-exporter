# TradingView Automation Platform

A Python automation platform built around TradingView.

Originally started as a ForexFactory calendar exporter, the project has evolved into a complete TradingView automation server capable of:

- Receiving TradingView webhook alerts
- Capturing chart screenshots automatically
- Collecting TradingView news into SQLite
- Forwarding enriched alerts to Discord
- Providing a REST API for future integrations

---

# Features

## TradingView Webhook

Receive TradingView alert() webhooks.

Example:

```
TradingView
      │
      ▼
Flask Server
      │
      ▼
Webhook Parser
```

The webhook parser extracts

- Exchange
- Symbol
- Timeframe
- Signal
- Direction
- Candle data
- Chart URL

---

## Chart Automation

Supports TradingView chart automation through Selenium.

### Screenshot

Generate chart screenshots automatically.

```
https://www.tradingview.com/chart/?symbol=FX:UKOIL&interval=12
```

↓

```
FX_UKOIL_12_20260804_195004.png
```

### Share Link

Uses TradingView's native **Alt+S** shortcut.

Returns immutable TradingView snapshot links.

Example

```
https://www.tradingview.com/x/JASJUqzp/
```

---

### Clipboard

Uses TradingView's native

```
Ctrl + Shift + S
```

to copy PNG images directly into the Wayland clipboard.

Useful for Vision-capable LLMs.

---

## News Collector

Downloads TradingView News automatically.

Supported providers

- Reuters
- Dow Jones Newswires
- Trading Economics
- MoneyControl

Articles are stored in

```
tradingview/news/storage/feeds.sqlite
```

Duplicate articles are skipped automatically.

---

## Discord Integration

Instead of rebuilding Discord messages, the server forwards the original TradingView webhook payload.

The server enriches the message by attaching:

- Chart screenshot

while preserving

- embeds
- colors
- emojis
- formatting
- Cloudgazer fields

No Pine Script modifications are required.

---

## REST API

Current endpoint

```
POST /webhook/tradingview
```

Input

TradingView webhook JSON.

Output

```json
{
    "status":"ok",
    "symbol":"UKOIL",
    "exchange":"FX",
    "timeframe":"12",
    "chart_url":"...",
    "screenshot":"...",
    "news":{
        ...
    }
}
```

---

# Project Structure

```
tradingview/

├── server/
│   ├── app.py
│   ├── routes.py
│   └── service.py
│
├── webhook/
│   ├── parser.py
│   └── models.py
│
├── chart/
│   ├── capture.py
│   ├── share.py
│   ├── clipboard.py
│   ├── download.py
│   ├── utils.py
│   └── screenshots/
│
├── news/
│   ├── parser.py
│   ├── article_reader.py
│   ├── service.py
│   ├── readers/
│   └── storage/
│
├── discord/
│   └── client.py
│
└── api/
```

---

# Workflow

```
TradingView Alert
        │
        ▼
Webhook Parser
        │
        ├─────────────┐
        ▼             ▼
Chart Capture     News Update
        │             │
        └──────┬──────┘
               ▼
Discord Forwarder
               │
               ▼
Discord
```

---

# Requirements

- Python 3.14+
- Chromium
- ChromeDriver
- Selenium
- Flask
- SQLite
- Wayland (wl-paste)

---

# Roadmap

## Completed

- ForexFactory calendar exporter
- TradingView News scraper
- SQLite news database
- TradingView screenshot automation
- Share link extraction
- Clipboard image extraction
- TradingView webhook parser
- Flask webhook server
- Discord forwarding with screenshot attachment

---

## Planned

- Telegram integration
- WhatsApp integration
- Email notifications
- LLM market interpretation
- OCR
- Multi-timeframe screenshots
- Technical indicator extraction
- Historical alert database
- Dashboard
- Scheduler
- Docker deployment

---


## Cloudgazer Milestone

### TradingView Webhook
- Parse original TradingView Discord payload
- Preserve original Discord embeds
- Extract exchange, symbol and timeframe from chart URL
- Flask webhook endpoint
- Gunicorn service deployment
- Nginx reverse proxy configuration

### Chart Automation
- Automatic TradingView screenshot capture
- Session persistence
- Headless browser support
- Screenshot delivery to Discord

### News Engine
- TradingView news extraction
- Duplicate detection
- SQLite storage
- Background news processing

### Discord
- Original TradingView payload forwarding
- Screenshot attachment support
- Separate asynchronous news notifications

### AI Agent (Foundation)
- Modular agent package
- LM Studio / OpenAI-compatible client
- Prompt builder
- Structured response parser
- Initial macro confirmation workflow
- Local model testing with Fabliq-8B

### Infrastructure
- Debian VPS deployment
- systemd service
- Gunicorn
- HTTPS via Nginx


# License

MIT