"""Your strategies live here. Each strategy is a function that takes the list of
CLOSED candles and returns signals: [(index, 'buy' or 'sell', 'note'), ...]
Each candle is a dict: {t, o, h, l, c, v}  (t = open time in seconds)."""


def sma(a, n):
    out, s = [None] * len(a), 0.0
    for i, x in enumerate(a):
        s += x
        if i >= n:
            s -= a[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(a, n):
    out, k, p = [None] * len(a), 2 / (n + 1), None
    for i, x in enumerate(a):
        if i == n - 1:
            p = sum(a[:n]) / n
            out[i] = p
        elif i >= n:
            p = x * k + p * (1 - k)
            out[i] = p
    return out


def rsi(a, n=14):
    out = [None] * len(a)
    if len(a) <= n:
        return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = a[i] - a[i - 1]
        g += max(d, 0)
        l += max(-d, 0)
    g, l = g / n, l / n
    out[n] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    for i in range(n + 1, len(a)):
        d = a[i] - a[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n
        l = (l * (n - 1) + max(-d, 0)) / n
        out[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def crossover(a, b, i):
    return i > 0 and None not in (a[i], b[i], a[i - 1], b[i - 1]) and a[i] > b[i] and a[i - 1] <= b[i - 1]


def crossunder(a, b, i):
    return i > 0 and None not in (a[i], b[i], a[i - 1], b[i - 1]) and a[i] < b[i] and a[i - 1] >= b[i - 1]


def ema_cross(candles):
    """Sample: EMA 9 / 21 cross with RSI filter."""
    close = [c["c"] for c in candles]
    fast, slow, r = ema(close, 9), ema(close, 21), rsi(close, 14)
    sigs = []
    for i in range(1, len(candles)):
        if r[i] is None:
            continue
        if crossover(fast, slow, i) and r[i] < 70:
            sigs.append((i, "buy", "EMA 9 crossed above 21"))
        if crossunder(fast, slow, i) and r[i] > 30:
            sigs.append((i, "sell", "EMA 9 crossed below 21"))
    return sigs


# ---- What to watch: (symbol, timeframe, strategy function) ----
WATCH = [
    ("BTCUSDT", "15m", ema_cross),
    ("ETHUSDT", "1h", ema_cross),
    ("PAXGUSDT", "1h", ema_cross),  # PAXG = gold
]

def test_alert(candles):
    return [(len(candles) - 1, "buy", "Test alert, delete me")]


WATCH.append(("BTCUSDT", "5m", test_alert))
