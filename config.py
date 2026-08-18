import os
from pathlib import Path

#
# Discord
#

DISCORD_WEBHOOK = (
    "https://discord.com/api/webhooks/"
    "1473229078512533597/"
    "OIIhC2PIi3MTuxyF_Asn1EZj8VFSMsyESLmMdvK2oVseZVroaTj7UoTIjpDPIWzbveu_"
)

#
# TradingView
#

TRADINGVIEW_LAYOUT_ID = ""

#
# Storage
#

BASE_DIR = Path(__file__).resolve().parent

#
# Local LLM analytics
#

ANALYTICS_ENABLED = os.getenv(
    "ANALYTICS_ENABLED", "true"
).lower() in {"1", "true", "yes", "on"}

ANALYTICS_VISION = os.getenv(
    "LMSTUDIO_VISION", "false"
).lower() in {"1", "true", "yes", "on"}

ANALYTICS_NEWS_LIMIT = int(
    os.getenv("ANALYTICS_NEWS_LIMIT", "5")
)
