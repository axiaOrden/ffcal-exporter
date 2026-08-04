from pathlib import Path

from tradingview.chart.capture import capture_chart


CHART_URL = (
    "https://www.tradingview.com/chart/"
    "?symbol=FX%3AUKOIL"
    "&interval=12"
)


OUTPUT = (
    Path("debug")
    / "ukoil_12.png"
)


def main():

    screenshot = capture_chart(
        CHART_URL,
        OUTPUT,
        headless=True,
    )

    print()
    print("=" * 80)
    print(f"Saved: {screenshot}")
    print("=" * 80)


if __name__ == "__main__":
    main()
