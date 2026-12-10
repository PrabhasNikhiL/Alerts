
from datetime import datetime
from zoneinfo import ZoneInfo


FAST_LENGTH = 12
SLOW_LENGTH = 26
SIGNAL_LENGTH = 9

IST = ZoneInfo("Asia/Kolkata")


# ==========================================
# PART 1: MACD STRATEGY
# ==========================================

def ema(values, length):
    result = [None] * len(values)

    if len(values) < length:
        return result

    current = sum(values[:length]) / length
    result[length - 1] = current
    multiplier = 2.0 / (length + 1)

    for i in range(length, len(values)):
        current = (
            values[i] * multiplier
            + current * (1.0 - multiplier)
        )
        result[i] = current

    return result


def macd(values):
    fast = ema(values, FAST_LENGTH)
    slow = ema(values, SLOW_LENGTH)

    macd_line = [
        None if f is None or s is None else f - s
        for f, s in zip(fast, slow)
    ]

    valid_values = [
        value for value in macd_line
        if value is not None
    ]

    valid_signal = ema(valid_values, SIGNAL_LENGTH)

    signal_line = [None] * len(values)
    position = 0

    for i, value in enumerate(macd_line):
        if value is not None:
            signal_line[i] = valid_signal[position]
            position += 1

    return macd_line, signal_line


def crossover(a_prev, b_prev, a_now, b_now):
    if None in (a_prev, b_prev, a_now, b_now):
        return False

    return a_prev <= b_prev and a_now > b_now


def crossunder(a_prev, b_prev, a_now, b_now):
    if None in (a_prev, b_prev, a_now, b_now):
        return False

    return a_prev >= b_prev and a_now < b_now


def calculate_direction(candles):
    closes = [c["close"] for c in candles]
    macd_line, signal_line = macd(closes)

    directions = []
    direction = 0

    for i in range(len(candles)):
        if i > 0:
            bullish = (
                crossover(
                    macd_line[i - 1],
                    signal_line[i - 1],
                    macd_line[i],
                    signal_line[i],
                )
                and macd_line[i] is not None
                and macd_line[i] < 0
            )

            bearish = (
                crossunder(
                    macd_line[i - 1],
                    signal_line[i - 1],
                    macd_line[i],
                    signal_line[i],
                )
                and macd_line[i] is not None
                and macd_line[i] > 0
            )

            if bullish:
                direction = 1
            elif bearish:
                direction = -1

        directions.append(direction)

    return directions


def check_signals(symbol, candles_4h, candles_1h, candles_15m):
    if len(candles_4h) < 50 or len(candles_1h) < 50:
        return []

    if not candles_15m:
        return []

    directions_4h = calculate_direction(candles_4h)

    closes_1h = [c["close"] for c in candles_1h]
    macd_1h, signal_1h = macd(closes_1h)

    signals = []

    for i in range(1, len(candles_1h)):
        confirmation_time = candles_1h[i]["close_time"]

        direction = 0

        for j, candle_4h in enumerate(candles_4h):
            if candle_4h["close_time"] <= confirmation_time:
                direction = directions_4h[j]
            else:
                break

        bullish = (
            crossover(
                macd_1h[i - 1],
                signal_1h[i - 1],
                macd_1h[i],
                signal_1h[i],
            )
            and macd_1h[i] is not None
            and macd_1h[i] < 0
        )

        bearish = (
            crossunder(
                macd_1h[i - 1],
                signal_1h[i - 1],
                macd_1h[i],
                signal_1h[i],
            )
            and macd_1h[i] is not None
            and macd_1h[i] > 0
        )

        side = None

        if direction == 1 and bullish:
            side = "BUY"
        elif direction == -1 and bearish:
            side = "SELL"

        if side is None:
            continue

        next_15m = next(
            (
                candle for candle in candles_15m
                if candle["time"] == confirmation_time + 1
            ),
            None,
        )

        if next_15m is None:
            continue

        alert_time = next_15m["close_time"]

        message = (
            f"{'🟢' if side == 'BUY' else '🔴'} "
            f"MTF MACD {side} OPPORTUNITY | {symbol} | "
            f"4H + 1H "
            f"{'bullish' if side == 'BUY' else 'bearish'} "
            f"MACD confirmation"
        )

        signals.append({
            "symbol": symbol,
            "side": side,
            "strategy": "MACD",
            "confirmation_time": confirmation_time,
            "alert_time": alert_time,
            "message": message,
        })

    return signals


# ==========================================
# PART 2: CRYPTO ORB STRATEGY v3.0
# TIMEFRAME: 15 MINUTES
# TIMEZONE: ASIA/KOLKATA
# ==========================================

def check_orb_signals(symbol, candles_15m):

    if not candles_15m:
        return []

    signals = []

    orb_high = None
    orb_low = None
    range_ready = False

    breakout_high = None
    breakout_low = None
    breakout_direction = 0
    breakout_bar = None

    buy_used_today = False
    sell_used_today = False

    for i, candle in enumerate(candles_15m):

        local_time = datetime.fromtimestamp(
            candle["time"] / 1000,
            IST,
        )

        hour = local_time.hour
        minute = local_time.minute

        # ======================================
        # DAILY OPENING RANGE RESET
        # ======================================

        range_start = hour == 5 and minute == 30
        range_end = hour == 9 and minute == 30

        in_range = (
            (hour > 5 or (hour == 5 and minute >= 30))
            and
            (hour < 9 or (hour == 9 and minute < 30))
        )

        if range_start:
            orb_high = candle["high"]
            orb_low = candle["low"]
            range_ready = False

            breakout_high = None
            breakout_low = None
            breakout_direction = 0
            breakout_bar = None

            buy_used_today = False
            sell_used_today = False

        elif in_range:
            if orb_high is None:
                orb_high = candle["high"]
                orb_low = candle["low"]
            else:
                orb_high = max(orb_high, candle["high"])
                orb_low = min(orb_low, candle["low"])

        if range_end:
            range_ready = (
                orb_high is not None
                and orb_low is not None
            )

        # ======================================
        # TRADING WINDOW
        # 9:30 AM TO 11:45 PM IST
        # ======================================

        trading_window = (
            range_ready
            and orb_high is not None
            and orb_low is not None
            and not in_range
            and (
                (hour > 9 or (hour == 9 and minute >= 30))
                and
                (hour < 23 or (hour == 23 and minute < 45))
            )
        )

        candle_body = abs(
            candle["close"] - candle["open"]
        )

        # ======================================
        # BREAKOUT CONDITIONS
        # ======================================

        buy_breakout = (
            trading_window
            and candle["close"] > candle["open"]
            and candle["close"] > orb_high
            and (
                candle["close"] - orb_high
                >= candle_body * 0.50
            )
        )

        sell_breakout = (
            trading_window
            and candle["close"] < candle["open"]
            and candle["close"] < orb_low
            and (
                orb_low - candle["close"]
                >= candle_body * 0.50
            )
        )

        # ======================================
        # NEXT-CANDLE CONFIRMATION
        # ======================================

        buy_confirmed = (
            breakout_direction == 1
            and breakout_bar is not None
            and i == breakout_bar + 1
            and candle["high"] > breakout_high
            and candle["close"] > breakout_high
        )

        sell_confirmed = (
            breakout_direction == -1
            and breakout_bar is not None
            and i == breakout_bar + 1
            and candle["low"] < breakout_low
            and candle["close"] < breakout_low
        )

        # ======================================
        # DAILY SIGNAL LIMITS
        # ======================================

        if buy_confirmed and not buy_used_today:

            buy_used_today = True

            message = (
                f"🟢 ORB BUY CONFIRMED | {symbol} | "
                f"Close: {candle['close']}"
            )

            signals.append({
                "symbol": symbol,
                "side": "BUY",
                "strategy": "ORB",
                "confirmation_time": candle["close_time"],
                "alert_time": candle["close_time"],
                "message": message,
            })

        if sell_confirmed and not sell_used_today:

            sell_used_today = True

            message = (
                f"🔴 ORB SELL CONFIRMED | {symbol} | "
                f"Close: {candle['close']}"
            )

            signals.append({
                "symbol": symbol,
                "side": "SELL",
                "strategy": "ORB",
                "confirmation_time": candle["close_time"],
                "alert_time": candle["close_time"],
                "message": message,
            })

        # ======================================
        # EXPIRE PREVIOUS BREAKOUT SETUP
        # ======================================

        if (
            breakout_bar is not None
            and i >= breakout_bar + 1
        ):
            breakout_high = None
            breakout_low = None
            breakout_direction = 0
            breakout_bar = None

        # ======================================
        # STORE NEW BREAKOUT
        # ======================================

        if buy_breakout:
            breakout_high = candle["high"]
            breakout_low = candle["low"]
            breakout_direction = 1
            breakout_bar = i

        elif sell_breakout:
            breakout_high = candle["high"]
            breakout_low = candle["low"]
            breakout_direction = -1
            breakout_bar = i

    return signals
# ==========================================
# PART 3: MTF MACD "LIVE" (matches Pine lookahead_on)
# Reads the still-forming 1H and 4H candle
# at every closed 15M candle.
# ==========================================

def check_signals_live(symbol, candles_4h, candles_1h, candles_15m):
    from bisect import bisect_left

    if len(candles_4h) < 50 or len(candles_1h) < 50:
        return []

    if len(candles_15m) < 2:
        return []

    closes_1h = [c["close"] for c in candles_1h]
    times_1h = [c["time"] for c in candles_1h]
    closes_4h = [c["close"] for c in candles_4h]
    times_4h = [c["time"] for c in candles_4h]

    directions_4h = calculate_direction(candles_4h)

    def forming(closes, times, period_ms, candle_time, price):
        bucket = (candle_time // period_ms) * period_ms
        count = bisect_left(times, bucket)
        values = closes[:count] + [price]
        macd_line, signal_line = macd(values)
        return macd_line[-1], signal_line[-1]

    first_time = candles_15m[0]["time"]
    direction = 0

    for j, candle_4h in enumerate(candles_4h):
        if candle_4h["close_time"] < first_time:
            direction = directions_4h[j]
        else:
            break

    signals = []
    prev = None

    for candle in candles_15m:
        price = candle["close"]

        m1, s1 = forming(
            closes_1h, times_1h, 3600000,
            candle["time"], price,
        )
        m4, s4 = forming(
            closes_4h, times_4h, 14400000,
            candle["time"], price,
        )

        if prev is not None:
            pm1, ps1, pm4, ps4 = prev

            bullish_4h = (
                crossover(pm4, ps4, m4, s4)
                and m4 is not None
                and m4 < 0
            )

            bearish_4h = (
                crossunder(pm4, ps4, m4, s4)
                and m4 is not None
                and m4 > 0
            )

            if bullish_4h:
                direction = 1
            elif bearish_4h:
                direction = -1

            bullish_1h = (
                crossover(pm1, ps1, m1, s1)
                and m1 is not None
                and m1 < 0
            )

            bearish_1h = (
                crossunder(pm1, ps1, m1, s1)
                and m1 is not None
                and m1 > 0
            )

            side = None

            if direction == 1 and bullish_1h:
                side = "BUY"
            elif direction == -1 and bearish_1h:
                side = "SELL"

            if side is not None:
                message = (
                    f"{'🟢' if side == 'BUY' else '🔴'} "
                    f"MTF MACD {side} OPPORTUNITY (LIVE) | "
                    f"{symbol} | 4H + 1H "
                    f"{'bullish' if side == 'BUY' else 'bearish'} "
                    f"MACD confirmation"
                )

                signals.append({
                    "symbol": symbol,
                    "side": side,
                    "strategy": "MACD_LIVE",
                    "confirmation_time": candle["close_time"],
                    "alert_time": candle["close_time"],
                    "message": message,
                })

        prev = (m1, s1, m4, s4)

    return signals
