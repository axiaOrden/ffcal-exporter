from tradingview.server.service import process_alert


payload = {
    "exchange": "FX",
    "symbol": "UKOIL",
    "timeframe": "12",
}

result = process_alert(payload)

print(result)