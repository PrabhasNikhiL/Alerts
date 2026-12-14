
import json
import os
import subprocess
import urllib.parse
import urllib.request
import time

from strategies import check_signals, check_orb_signals, check_signals_live


SYMBOL = "ETHUSDT"
PAIR = "B-ETH_USDT"

STATE_FILE = "state.json"

COINDCX_URL = (
    "https://public.coindcx.com/market_data/candlesticks"
)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def current_time_ms():
    return int(time.time() * 1000)


def fetch_candles(resolution, days):
    now_seconds = int(time.time())

    params = urllib.parse.urlencode({
        "pair": PAIR,
        "from": now_seconds - days * 86400,
        "to": now_seconds,
        "resolution": resolution,
        "pcode": "f",
    })

    url = f"{COINDCX_URL}?{params}"

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "PersonalTradingBot"},
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    if isinstance(data, dict):
        if data.get("s") != "ok":
            raise RuntimeError("CoinDCX candle API returned an error.")
        data = data.get("data", [])

    now = current_time_ms()
    candles = []

    for item in data:
        candle_time = int(item["time"])

        if candle_time < 1000000000000:
            candle_time *= 1000

        duration = int(resolution) * 60000
        close_time = candle_time + duration - 1

        if close_time >= now:
            continue

        candles.append({
            "time": candle_time,
            "open": float(item["open"]),
            "high": float(item["high"]),
            "low": float(item["low"]),
            "close": float(item["close"]),
            "volume": float(item["volume"]),
            "close_time": close_time,
        })

    candles.sort(key=lambda candle: candle["time"])

    unique = {}

    for candle in candles:
        unique[candle["time"]] = candle

    return list(unique.values())


def aggregate_candles(candles, period_minutes, source_minutes):
    period_ms = period_minutes * 60000
    source_ms = source_minutes * 60000

    groups = {}

    for candle in candles:
        bucket = (
            candle["time"] // period_ms
        ) * period_ms

        groups.setdefault(bucket, []).append(candle)

    result = []

    expected_count = period_minutes // source_minutes

    for bucket in sorted(groups):
        group = sorted(
            groups[bucket],
            key=lambda candle: candle["time"],
        )

        if len(group) != expected_count:
            continue

        expected_times = [
            bucket + i * source_ms
            for i in range(expected_count)
        ]

        actual_times = [
            candle["time"] for candle in group
        ]

        if actual_times != expected_times:
            continue

        result.append({
            "time": bucket,
            "open": group[0]["open"],
            "high": max(c["high"] for c in group),
            "low": min(c["low"] for c in group),
            "close": group[-1]["close"],
            "volume": sum(c["volume"] for c in group),
            "close_time": bucket + period_ms - 1,
        })

    return result


def load_state():
    if not os.path.exists(STATE_FILE):
        return {"sent_signals": []}

    with open(STATE_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(state, file, indent=2)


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
        "text": message,
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=payload,
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError("Telegram rejected the message.")

    print("Telegram message sent successfully.")


def commit_state():
    subprocess.run(
        ["git", "config", "user.name", "Trading Alert Bot"],
        check=True,
    )

    subprocess.run(
        ["git", "config", "user.email", "actions@github.com"],
        check=True,
    )

    subprocess.run(["git", "add", STATE_FILE], check=True)

    result = subprocess.run(["git", "diff", "--cached", "--quiet"])

    if result.returncode == 1:
        subprocess.run(
            ["git", "commit", "-m", "Update alert memory"],
            check=True,
        )

        subprocess.run(["git", "push"], check=True)


def run_bot():
    now = current_time_ms()

    print("Connecting to CoinDCX Futures...")
    print(f"Market: {SYMBOL}")

    candles_1h = fetch_candles("60", 30)
    candles_5m = fetch_candles("5", 3)

    candles_4h = aggregate_candles(
        candles_1h, 240, 60
    )

    candles_15m = aggregate_candles(
        candles_5m, 15, 5
    )

    print(f"1H candles: {len(candles_1h)}")
    print(f"4H candles: {len(candles_4h)}")
    print(f"15M candles: {len(candles_15m)}")

    if len(candles_4h) < 50 or len(candles_1h) < 50:
        raise RuntimeError("Not enough candle history.")

    state = load_state()
    sent = set(state.get("sent_signals", []))

    macd_signals = check_signals(
        SYMBOL,
        candles_4h,
        candles_1h,
        candles_15m,
    )

    orb_signals = check_orb_signals(
        SYMBOL,
        candles_15m,
    )

    signals = macd_signals + orb_signals + check_signals_live(SYMBOL, candles_4h, candles_1h, candles_15m)

    print(f"MACD signals found: {len(macd_signals)}")
    print(f"ORB signals found: {len(orb_signals)}")
    for s in macd_signals[-5:]:
        ts = time.gmtime(s["alert_time"] / 1000 + 19800)
        print("MACD", s["side"], "alert time IST:", time.strftime("%Y-%m-%d %H:%M", ts))
    live_only = [s for s in signals if s["strategy"] == "MACD_LIVE"]
    print("LIVE signals found:", len(live_only))
    for s in live_only[-6:]:
        ts = time.gmtime(s["alert_time"] / 1000 + 19800)
        print("LIVE", s["side"], "alert time IST:", time.strftime("%Y-%m-%d %H:%M", ts))
    for signal in signals:
        if signal["alert_time"] > now:
            continue

        if now - signal["alert_time"] > 20 * 60 * 1000:
            continue

        signal_id = (
            f"{signal['strategy']}_"
            f"{signal['symbol']}_"
            f"{signal['side']}_"
            f"{signal['confirmation_time']}"
        )

        if signal_id in sent:
            continue

        send_telegram(signal["message"])

        sent.add(signal_id)

        state["sent_signals"] = sorted(sent)

        save_state(state)
        commit_state()

    print("CoinDCX alert check completed.")


if __name__ == "__main__":
    if os.environ.get("TEST_TELEGRAM") == "true":
        send_telegram("✅ Telegram connection test successful!")
    else:
        run_bot()
