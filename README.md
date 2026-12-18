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

### Webhook Screenshot Batches

Every accepted webhook captures the original alert chart plus one
chart per distinct instrument in the news database. One batch uses
one authenticated Chromium session and is written to
`tradingview/chart/screenshots/<batch_id>/` with a `manifest.json`
next to the PNG files.

Every chart in the batch uses the alert's timeframe. Numeric TradingView
intervals are minutes: `5` means five minutes, `60` means one hour; `30S`
means thirty seconds. The verifier reads the selected interval control
(`aria-checked="true"`) when the authenticated profile displays favorite
timeframes. It checks the symbol and interval again after rendering settles,
before writing the PNG. The first favorite button is not the active interval.

#### Authenticated profile and indicators

Browser setup and screenshot capture share the dedicated profile at
`~/.config/forexfactory-scraper/chromium-profile`. To sign in or renew its
TradingView session, run:

```bash
.venv/bin/python main.py news --setup
```

Log in, verify your avatar and chart indicators, then press Enter in the
terminal so setup closes Chromium and releases the profile lock. Closing
only the browser window leaves setup waiting for Enter and can block captures.
An existing authenticated profile is reused; setup is only needed when its
session is missing or expired.

Set `CHROMIUM_USER_DATA_DIR` and `CHROMIUM_PROFILE_DIRECTORY` if the intended
profile is elsewhere. The user-data directory contains the profile directory
(`Default` by default). Production must use a profile authenticated under the
service user's account; a local login does not automatically exist on the server.

To select a particular saved chart and its indicators, optionally set
`TRADINGVIEW_LAYOUT_ID` in `.env` to the ID in `/chart/ID/`. Every batch chart
then opens that layout with the alert's symbol and timeframe. Save indicator
changes in TradingView first. When this setting is empty, the original alert
URL is used unless its symbol needs remapping, and related markets use generic
chart URLs in the same Chromium profile.

The manifest keeps both identifiers for each target:

```
original_symbol_id   news/webhook identifier (never rewritten)
chart_symbol_id      identifier actually loaded on TradingView
resolution           "unchanged" or "mapped"
```

News identifiers are not always valid TradingView chart identifiers.
They are resolved at capture time through a configurable mapping;
stored news rows are never modified. The built-in mappings were
verified against live charts:

```
TVC:SOLUSD -> COINBASE:SOLUSD
TVC:USDIDR -> FX_IDC:USDIDR
```

Extend or override them without a code change:

```
TRADINGVIEW_SYMBOL_MAP='{"TVC:XAUUSD": "FX_IDC:XAUUSD"}'
```

Captures are validated before saving: invalid-symbol pages, login
dialogs, loading overlays, wrong symbols and wrong intervals are
rejected. Failures are classified as `invalid_symbol`,
`chart_timeout`, `browser_failure`, `authentication_failure` or
`network_failure`; only transient categories are retried, and a
dead browser session stops the batch instead of burning retries.

#### Discord delivery

Every captured chart is forwarded to Discord as its own message with
the PNG attached. The original alert chart is captured first, so it
is also delivered first; each remaining chart is uploaded immediately
after its own capture, not after the whole batch. Each message carries
the resolved exchange, symbol, timeframe, capture timestamp and
source (`alert chart` or `news database`), plus the original webhook
identifier when a mapping changed it.

Delivery is independent of capture:

- A chart is only sent once per batch; a repeated delivery of the
  same resolved chart is recorded as `skipped_duplicate`.
- HTTP 429 responses wait for Discord's `retry_after` (capped at 30s)
  and retry up to three times; 5xx and connection errors back off.
  Other 4xx responses are not retried.
- A failed upload never stops the remaining captures and never marks
  a chart as uncaptured.

All screenshots and the manifest are written locally regardless of
delivery. Each manifest entry keeps the two states apart:

```
symbols[].status           capture: pending | success | failed
symbols[].discord.status   delivery: delivered | failed |
                                     skipped_duplicate |
                                     not_attempted
symbols[].discord.message_id / http_status / error
```

The manifest totals them as `screenshot_successes`,
`screenshot_failures`, `discord_delivered`, `discord_failed`,
`discord_skipped` and `discord_not_attempted`.

If `DISCORD_WEBHOOK` is empty the batch still captures every chart,
logs a warning and records delivery as `not_attempted`.

The batch runs before news collection for the same alert: one
Chromium session captures every chart, closes, and only then does the
news job start. Scraping therefore never delays the market
screenshots.

#### Batch timings

Each `manifest.json` records the phases of the batch under `timings`
(seconds), and the same numbers are printed as one `[timing] batch=...`
log line when the batch ends:

```
database_read_seconds        news symbol lookup before capture
target_build_seconds         resolution, dedupe, URL/filename building
profile_lock_wait_seconds    waiting for the shared Chromium profile
browser_start_seconds        ChromeDriver + Chromium session startup
chart_navigation_seconds     driver.get() per chart, summed
chart_readiness_seconds      readiness wait + settle, summed
readiness_wait_seconds       UI polling and verification only
chart_settle_seconds         candle drawing pause only
promo_dismissal_seconds      promo-card dismissal only
screenshot_capture_seconds   PNG write per chart, summed
discord_delivery_seconds     Discord upload per chart, summed
per_chart_seconds            navigation + readiness, summed
browser_shutdown_seconds     driver.quit()
batch_total_seconds          whole batch, equals duration_seconds
```

`chart_readiness_seconds` contains the `readiness_wait`,
`chart_settle` and `promo_dismissal` phases, so do not add those
three to the batch total. Per-chart values are in
`symbols[].timings` and include retries. Webhook, queue and news
timings are printed as `[timing] webhook ...`, `[timing] screenshot
batch=...` (`queued`, `run`, `webhook_to_batch`), `[timing] news ...`
and `[timing] analytics ...`.

#### Environment variables

| Variable | Purpose | Default |
| --- | --- | --- |
| `DISCORD_WEBHOOK` | Discord webhook URL (required) | none |
| `TRADINGVIEW_SYMBOL_MAP` | Extra symbol mappings as JSON | built-in map |
| `TRADINGVIEW_LAYOUT_ID` | Saved chart layout used for every batch target | empty; use alert/generic URLs |
| `CHROMIUM_USER_DATA_DIR` | Dedicated Chromium user-data directory | `~/.config/forexfactory-scraper/chromium-profile` |
| `CHROMIUM_PROFILE_DIRECTORY` | Profile folder inside the user-data directory | `Default` |
| `NEWS_DATABASE_PATH` | Alternative SQLite file | `tradingview/news/storage/feeds.sqlite` |
| `SHUTDOWN_GRACE_SECONDS` | Drain window on SIGINT/SIGTERM | `60` |
| `ANALYTICS_ENABLED` | Run LM Studio analysis after capture | `false` |
| `ANALYTICS_NEWS_LIMIT` | Stored articles sent to the model | `5` |
| `LMSTUDIO_URL` | OpenAI-compatible chat endpoint | `http://127.0.0.1:1234/v1/chat/completions` |
| `LMSTUDIO_MODEL` | Loaded model name | `lfm2.5-2.6b-sft-fable5-glint` |
| `LMSTUDIO_VISION` | Send the chart image to the model | `false` |

`.env.example` lists every variable with safe placeholders. Copy it
to `.env` and fill in real values. Secrets belong in `.env`
(git-ignored) or the process environment; never commit them.

#### Queue limitations

Screenshot, news and analytics jobs use in-memory
`ThreadPoolExecutor` queues, one worker each per process:

- Queued alerts are lost on `SIGKILL` and are not shared between
  Gunicorn workers. Cross-process browser safety comes from the
  shared `flock` on the Chromium profile, not from the queues.
- Normal `SIGINT`/`SIGTERM` shutdown drains queued work for
  `SHUTDOWN_GRACE_SECONDS` and logs anything still running, so
  accepted webhooks are not dropped silently. Keep the supervisor's
  grace period longer than this window.
- Do not run Gunicorn with `--preload`: the executors are created at
  import time and threads do not survive a fork.
- A batch waits behind any running screenshot batch. News
  collection for an alert starts only after that alert's batch has
  closed the browser, so a five-market batch delays its own news
  update by roughly one to two minutes.

#### Gunicorn

```bash
gunicorn -c gunicorn.conf.py tradingview.server.app:app
```

`gunicorn.conf.py` contains the recommended values and the reason for
each one. Summary: one `gthread` worker with four threads, `timeout
180`, `graceful_timeout 90`, `preload_app = False`.

- **One process, several threads.** Every worker process builds its
  own executors and its own Chromium session. Further processes do not
  add screenshot throughput (the profile lock serializes browsers
  anyway) and they lose the ability to say which process owns a
  queued alert.
- **No `--preload`.** The executors are created at import time and
  threads do not survive a fork, so the app must be imported inside
  each worker.
- **Signal handling.** Gunicorn replaces signal handlers around app
  import, and the order differs between releases, so the Flask
  handlers cannot be assumed to survive. `gunicorn.conf.py` calls
  `install_shutdown_hooks()` from `post_worker_init`, which runs
  after the worker is fully initialised; the worker then drains its
  queues on SIGTERM/SIGINT and exits. Gunicorn's `worker_exit` hook is
  deliberately unused: in current releases it runs in the master,
  after the worker is already gone.
- **Timeouts.** `timeout` bounds request handling, not background
  batches; a running batch keeps the worker's heartbeat alive. It
  must stay above the synchronous Discord POST (two 60s socket
  timeouts) used when an alert is accepted.
- **Graceful window.** `graceful_timeout` must exceed
  `SHUTDOWN_GRACE_SECONDS`, otherwise the master SIGKILLs a worker in
  the middle of a drain. Keep systemd's `TimeoutStopSec` above
  `graceful_timeout` too, e.g. `TimeoutStopSec=120`.
- **Unexpected worker death.** A SIGKILLed worker (timeout abort or
  OOM) loses its queued alerts and leaves its manifest at
  `status: running`. The kernel releases the profile `flock`, so the
  next worker starts a browser immediately; the killed worker's
  partial PNGs and manifest stay in the batch directory.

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

Analytics is paused for the current deployment milestone: the flag defaults to
`false`, and when it is false the analytics job is never submitted, so no LLM
request is made. The agent code is kept for future development; enable it
again with `ANALYTICS_ENABLED=true`.

Configuration environment variables:

```bash
ANALYTICS_ENABLED=false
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

If initial Discord forwarding fails, the webhook still queues screenshots
and news. The response reports `discord_alert.status` as `failed`, and the
server logs the failure type. Screenshots are saved locally even when
`DISCORD_WEBHOOK` is missing; Discord uploads still require a working webhook.

To simulate a notification using the checked-in sample (including real Discord
delivery when configured), run `.venv/bin/python test_service.py`.

To exercise the HTTP route against a running server:

```bash
curl --fail-with-body -H 'Content-Type: application/json' \
  --data-binary @sample_alert.json http://127.0.0.1:8080/webhook/tradingview
```

The accepted response reports queued work, not completed captures. Check the
batch logs and `manifest.json` for capture and delivery results. The sample
requests `TVC:GOLD` on five-minute candles and also triggers related-market
captures, news processing, and analytics if enabled.

Run automated checks with `.venv/bin/python -m unittest discover -s tests`.
To include the real Chromium interval-selector regression tests, use:

```bash
RUN_BROWSER_TESTS=1 .venv/bin/python -m unittest discover -s tests
```

The browser tests reuse the dedicated profile; finish browser setup first.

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
    "discord_alert": {
        "status":"sent"
    },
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
