import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent

# Local, untracked secrets. Production environments can also
# provide the same variables directly in the process environment.
load_dotenv(BASE_DIR / ".env")

#
# Discord
#

DISCORD_WEBHOOK = os.getenv(
    "DISCORD_WEBHOOK", ""
).strip()

#
# TradingView
#

TRADINGVIEW_LAYOUT_ID = ""

#
# Local LLM analytics
#
# Disabled by default: the screenshot pipeline is the supported
# feature, and the agent code stays for future development.

ANALYTICS_ENABLED = os.getenv(
    "ANALYTICS_ENABLED", "false"
).lower() in {"1", "true", "yes", "on"}

ANALYTICS_VISION = os.getenv(
    "LMSTUDIO_VISION", "false"
).lower() in {"1", "true", "yes", "on"}

ANALYTICS_NEWS_LIMIT = int(
    os.getenv("ANALYTICS_NEWS_LIMIT", "5")
)
