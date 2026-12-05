import json
import os
import subprocess
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from strategies import check_signals

# ==========================================
# CONFIGURATION
# ==========================================

SYMBOLS = ["ETHUSDT"]
STATE_FILE = "state.json"

BINANCE_URL = "https://api.binance.com/api/v3/klines"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()


# ==========================================
# BINANCE DATA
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

    with urllib.request.urlopen(request, timeout=30) as response:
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
# LOAD ALERT MEMORY
# ==========================================

def load_state():

    if not os.path.exists(STATE_FILE):
        return {"sent_signals": []}

    with open(STATE_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_state(state):

    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(state, file, indent=2)


# ==========================================
# TELEGRAM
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

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError("Telegram rejected the message.")

    print("Telegram message sent successfully.")


# ==========================================
# SAVE STATE TO GITHUB
# ==========================================

def commit_state():

    subprocess.run(
        ["git", "config", "user.name", "Trading Alert Bot"],
        check=True
    )

    subprocess.run(
        ["git", "config", "user.email", "actions@github.com"],
        check=True
    )

    subprocess.run(
        ["git", "add", STATE_FILE],
        check=True
    )

    result = subprocess.run(
        ["git", "diff", "--cached", "--quiet"]
    )

    if result.returncode == 1:
        subprocess.run(
            ["git", "commit", "-m", "Update alert memory"],
            check=True
        )

        subprocess.run(
            ["git", "push"],
            check=True
        )

        print("Alert memory saved to GitHub.")


# ==========================================
# MAIN BOT
# ==========================================

def run_bot():

    state = load_state()
    sent = set(state.get("sent_signals", []))

    for symbol in SYMBOLS:

        print(f"Checking {symbol}...")

        candles_4h = fetch_candles(symbol, "4h")
        candles_1h = fetch_candles(symbol, "1h")
        candles_15m = fetch_candles(symbol, "15m")

        print(
            f"4H candles: {len(candles_4h)} | "
            f"1H candles: {len(candles_1h)} | "
            f"15M candles: {len(candles_15m)}"
        )

        signals = check_signals(
            symbol,
            candles_4h,
            candles_1h,
            candles_15m
        )

        for signal in signals:

            signal_id = (
                f"{signal['symbol']}_"
                f"{signal['side']}_"
                f"{signal['confirmation_time']}"
            )

            if signal_id in sent:
                print("Already sent. Skipping duplicate.")
                continue

            send_telegram(signal["message"])

            sent.add(signal_id)
            state["sent_signals"] = sorted(sent)

            save_state(state)
            commit_state()

    print("Bot finished successfully.")


if __name__ == "__main__":
    run_bot()
