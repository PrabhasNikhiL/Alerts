"""24/7 strategy alert bot. Standard library only, no installs needed.
Env vars: TELEGRAM_TOKEN, TELEGRAM_CHAT_ID
Usage:  python alert_bot.py          -> loops forever (PC, Raspberry Pi, VPS, Termux)
        python alert_bot.py --once   -> one pass then exit (GitHub Actions)"""
import json, os, sys, time, urllib.request, urllib.parse
import strategies

HOSTS = ["https://data-api.binance.vision", "https://api.binance.com"]
TF_SECONDS = {"1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600,
              "2h": 7200, "4h": 14400, "1d": 86400, "1w": 604800}
STATE_FILE = os.environ.get("STATE_FILE", "state.json")


def get_json(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "alert-bot", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def fetch_klines(symbol, tf, limit=500):
    err = None
    for h in HOSTS:
        try:
            rows = get_json(f"{h}/api/v3/klines?symbol={symbol}&interval={tf}&limit={limit}")
            return [{"t": r[0] // 1000, "o": float(r[1]), "h": float(r[2]), "l": float(r[3]),
                     "c": float(r[4]), "v": float(r[5])} for r in rows]
        except Exception as e:
            err = e
    raise err


def send_telegram(text):
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    token, chat = (token or "").strip(), (chat or "").strip()    
    if not token or not chat:
        print("[no telegram config]", text)
        return
    get_json(f"https://api.telegram.org/bot{token}/sendMessage",
             json.dumps({"chat_id": chat, "text": text}).encode())


def load_state():
    try:
        return json.load(open(STATE_FILE))
    except Exception:
        return {}


def check_once(state, now=None, fetch=fetch_klines, notify=send_telegram):
    now = now or time.time()
    for symbol, tf, strat in strategies.WATCH:
        key = f"{symbol}|{tf}|{strat.__name__}"
        try:
            cs = fetch(symbol, tf)
        except Exception as e:
            print("fetch failed", key, e)
            continue
        closed = [c for c in cs if c["t"] + TF_SECONDS[tf] <= now]
        if len(closed) < 30:
            continue
        # first run: only look at the newest closed candle so old signals do not flood you
        last = state.get(key, closed[-2]["t"])
        for i, side, note in strat(closed):
            c = closed[i]
            if c["t"] > last:
                notify(f"{side.upper()} {symbol} {tf} @ {c['c']:.2f}\n{strat.__name__}: {note}")
        state[key] = closed[-1]["t"]
    return state


def main():
    once = "--once" in sys.argv
    while True:
        state = check_once(load_state())
        json.dump(state, open(STATE_FILE, "w"))
        if once:
            return
        time.sleep(30)


if __name__ == "__main__":
    main()
