
# ==========================================
# MTF MACD 4H-1H STRATEGY
# 15M ALERT ENGINE
# ==========================================

FAST_LENGTH = 12
SLOW_LENGTH = 26
SIGNAL_LENGTH = 9


def ema(values, length):
    if len(values) < length:
        return []

    multiplier = 2 / (length + 1)
    result = []

    current = sum(values[:length]) / length
    result.extend([None] * (length - 1))
    result.append(current)

    for value in values[length:]:
        current = (value * multiplier) + (
            current * (1 - multiplier)
        )
        result.append(current)

    return result


def macd(values):
    fast = ema(values, FAST_LENGTH)
    slow = ema(values, SLOW_LENGTH)

    macd_line = []

    for f, s in zip(fast, slow):
        if f is None or s is None:
            macd_line.append(None)
        else:
            macd_line.append(f - s)

    valid_values = [
        value if value is not None else 0.0
        for value in macd_line
    ]

    signal_line = ema(valid_values, SIGNAL_LENGTH)

    return macd_line, signal_line


def crossover(previous_a, previous_b, current_a, current_b):
    return (
        previous_a is not None
        and previous_b is not None
        and current_a is not None
        and current_b is not None
        and previous_a <= previous_b
        and current_a > current_b
    )


def crossunder(previous_a, previous_b, current_a, current_b):
    return (
        previous_a is not None
        and previous_b is not None
        and current_a is not None
        and current_b is not None
        and previous_a >= previous_b
        and current_a < current_b
    )


def check_signals(symbol, candles_4h, candles_1h, candles_15m):

    if len(candles_4h) < 50:
        return []

    if len(candles_1h) < 50:
        return []

    if not candles_15m:
        return []

    close_4h = [c["close"] for c in candles_4h]
    close_1h = [c["close"] for c in candles_1h]

    macd_4h, signal_4h = macd(close_4h)
    macd_1h, signal_1h = macd(close_1h)

    # ======================================
    # CALCULATE PERSISTENT 4H DIRECTION
    # ======================================

    direction = 0
    direction_at_close = {}

    for i in range(1, len(candles_4h)):

        bullish = (
            crossover(
                macd_4h[i - 1],
                signal_4h[i - 1],
                macd_4h[i],
                signal_4h[i]
            )
            and macd_4h[i] < 0
        )

        bearish = (
            crossunder(
                macd_4h[i - 1],
                signal_4h[i - 1],
                macd_4h[i],
                signal_4h[i]
            )
            and macd_4h[i] > 0
        )

        if bullish:
            direction = 1

        if bearish:
            direction = -1

        direction_at_close[candles_4h[i]["close_time"]] = direction

    # ======================================
    # FIND LATEST 1H CONFIRMATION
    # ======================================

    found_signals = []

    for i in range(1, len(candles_1h)):

        candle_1h = candles_1h[i]
        close_time = candle_1h["close_time"]

        available_directions = [
            close_time_4h
            for close_time_4h in direction_at_close
            if close_time_4h <= close_time
        ]

        if not available_directions:
            continue

        latest_4h_close = max(available_directions)
        direction = direction_at_close[latest_4h_close]

        bullish_1h = (
            crossover(
                macd_1h[i - 1],
                signal_1h[i - 1],
                macd_1h[i],
                signal_1h[i]
            )
            and macd_1h[i] < 0
        )

        bearish_1h = (
            crossunder(
                macd_1h[i - 1],
                signal_1h[i - 1],
                macd_1h[i],
                signal_1h[i]
            )
            and macd_1h[i] > 0
        )

        side = None

        if direction == 1 and bullish_1h:
            side = "BUY"

        elif direction == -1 and bearish_1h:
            side = "SELL"

        if side is None:
            continue

        # ==================================
        # FIND NEXT CLOSED 15M CANDLE
        # ==================================

        next_15m = next(
            (
                candle for candle in candles_15m
                if candle["time"] > close_time
            ),
            None
        )

        if next_15m is None:
            continue

        message = (
            f"🟢 MTF MACD BUY OPPORTUNITY | {symbol} | "
            "4H + 1H bullish MACD confirmation"
            if side == "BUY"
            else
            f"🔴 MTF MACD SELL OPPORTUNITY | {symbol} | "
            "4H + 1H bearish MACD confirmation"
        )

        found_signals.append({
            "symbol": symbol,
            "side": side,
            "confirmation_time": close_time,
            "alert_candle_time": next_15m["time"],
            "message": message
        })

    # Return only the latest signal.
    if not found_signals:
        return []

    return [found_signals[-1]]
