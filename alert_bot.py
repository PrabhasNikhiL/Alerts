
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# ==========================================
# CONFIGURATION
# ==========================================

SYMBOLS = ["ETHUSDT"]
INTERVALS = ["4h", "1h", "15m"]

BINANCE_URL = "https://api.binance.com/api/v3/klines"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()


# ==========================================
# BINANCE CANDLE DATA
# ==========================================

def fetch_candles(symbol, interval, limit=300):

    params = urllib.parse.urlencode({
        "symbol": symbol,
        "interval": interval,
        "limit": limit
    })

    url = f"{BINANCE_URL}?{params}"

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "PersonalTradingBot"}
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        data = json.loads(response.read().decode("utf-8"))

    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    candles = []

    for item in data:
        if int(item[6]) >= now_ms:
            continue

        candles.append({
            "time": int(item[0]),
            "open": float(item[1]),
            "high": float(item[2]),
            "low": float(item[3]),
            "close": float(item[4]),
            "volume": float(item[5]),
            "close_time": int(item[6])
        })

    return candles


# ==========================================
# TELEGRAM NOTIFICATION
# ==========================================

def send_telegram(message):

    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        raise ValueError("Telegram secrets are missing.")

    if "\n" in TELEGRAM_TOKEN or "\r" in TELEGRAM_TOKEN:
        raise ValueError("Telegram token contains a newline.")

    url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_TOKEN}/sendMessage"
    )

    payload = urllib.parse.urlencode({
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=payload,
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError("Telegram rejected the message.")

    print("Telegram notification sent successfully.")


# ==========================================
# STRATEGY ENGINE
# ==========================================

def run_bot():

    from strategies import check_signals

    for symbol in SYMBOLS:

        print(f"Checking {symbol}...")

        candles_4h = fetch_candles(symbol, "4h")
        candles_1h = fetch_candles(symbol, "1h")
        candles_15m = fetch_candles(symbol, "15m")

        print(
            f"4H: {len(candles_4h)}, "
            f"1H: {len(candles_1h)}, "
            f"15M: {len(candles_15m)}"
        )

        signals = check_signals(
            symbol,
            candles_4h,
            candles_1h,
            candles_15m
        )

        for signal in signals:
            send_telegram(signal["message"])


# ==========================================
# START
# ==========================================

if __name__ == "__main__":
    run_bot()
