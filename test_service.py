from tradingview.server.service import process_alert
import json
from pathlib import Path


payload = json.loads(
    Path(__file__).with_name("sample_alert.json").read_text()
)

result = process_alert(payload)

print(result)
