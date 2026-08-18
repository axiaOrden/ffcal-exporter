# TradingView Automation Platform

A Python automation platform built around TradingView.

Originally started as a ForexFactory calendar exporter, the project has evolved into a complete TradingView automation server capable of:

- Receiving TradingView webhook alerts
- Capturing chart screenshots automatically
- Collecting TradingView news into SQLite
- Analyzing stored news with a local LM Studio model
- Optionally analyzing chart images with a vision-capable model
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

Analyze the five latest GOLD articles already stored in SQLite using the local
LM Studio server (this does not scrape or download news):

```bash
python main.py news -a GOLD -x TVC -l 5
```

LM Studio is expected at `http://127.0.0.1:1234/v1/chat/completions`. The
default model is `lfm2.5-2.6b-sft-fable5-glint`; set `LMSTUDIO_MODEL` to use
another loaded model.

The model can also be selected per command:

```bash
python main.py news -a GOLD -x TVC -l 5 -m another-model
```

### Webhook analytics

Webhook processing includes a fourth asynchronous priority that combines the
TradingView alert with the latest stored news and sends the LM Studio analysis
to Discord. It waits for screenshot and news processing without delaying the
webhook response.

Configuration environment variables:

```bash
ANALYTICS_ENABLED=true
ANALYTICS_NEWS_LIMIT=5
LMSTUDIO_MODEL=lfm2.5-2.6b-sft-fable5-glint
LMSTUDIO_VISION=false
```

Set `LMSTUDIO_VISION=true` only when the selected model accepts image input.
The captured chart will then be included for technical analysis. If capture
fails, analytics automatically falls back to alert and news text.

---

## Discord Integration

Instead of rebuilding Discord messages, the server forwards the original TradingView webhook payload.

The server enriches the message by attaching:

- Chart screenshot
- Latest-news analysis
- Optional chart-image technical analysis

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
    "status":"accepted",
    "symbol":"UKOIL",
    "exchange":"FX",
    "timeframe":"12",
    "chart_url":"...",
    "screenshot": {
        "status":"processing"
    },
    "news": {
        "status":"processing"
    },
    "analytics": {
        "status":"processing",
        "vision":false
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
│   ├── analysis.py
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

The top-level `agent/` package contains the LM Studio client, request builder,
response parser, and analysis prompt.

---

# Workflow

```
TradingView Alert
        │
        ▼
Webhook Parser
        │
        │
        ├── Priority 1 ──► Original alert ───────────────┐
        ├── Priority 2 ──► Chart capture ────────────────┤
        └── Priority 3 ──► News update ────────┐         │
                                               ▼         │
                           Priority 4: LM Studio analysis│
                           (optional chart vision)       │
                                               │         │
                                               ▼         ▼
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
- Requests
- LM Studio (for local analytics)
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
- Database-only news analysis through LM Studio
- Asynchronous webhook analytics
- Optional vision-based chart technical analysis
- Discord-safe Markdown analysis delivery

---

## Planned

- Telegram integration
- WhatsApp integration
- Email notifications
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
- Multi-message Markdown analytics notifications

### AI Agent
- Modular agent package
- LM Studio / OpenAI-compatible client
- Prompt builder
- JSON, Markdown, and reasoning-field response parsing
- Macro signal-confirmation workflow
- Optional chart-image technical analysis
- Configurable local model selection

### Infrastructure
- Debian VPS deployment
- systemd service
- Gunicorn
- HTTPS via Nginx


# License

MIT
