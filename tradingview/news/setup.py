from browser import create_driver


LOGIN_URL = "https://www.tradingview.com/"


def run():

    driver = create_driver(
        attach=False,
        headless=False,
    )

    try:

        print(
            "\nOpening TradingView...\n"
        )

        driver.get(LOGIN_URL)

        input(
            "\n"
            "1. Log into TradingView.\n"
            "2. Verify your avatar is visible.\n"
            "3. Press Enter to save the session..."
        )

        print(
            "\nTradingView profile saved successfully."
        )

    finally:

        driver.quit()
