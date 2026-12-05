
FAST_LENGTH = 12
SLOW_LENGTH = 26
SIGNAL_LENGTH = 9


def ema(values, length):
    """Calculate EMA using the SMA of the first period as its seed."""
    if len(values) < length:
        return [None] * len(values)

    result = [None] * len(values)
    current = sum(values[:length]) / length
    result[length - 1] = current

    multiplier = 2.0 / (length + 1)

    for i in range(length, len(values)):
        current = values[i] * multiplier + current * (1 - multiplier)
        result[i] = current

    return result


def macd(values):
    """Calculate MACD line and signal line."""
    fast = ema(values, FAST_LENGTH)
    slow = ema(values, SLOW_LENGTH)

    macd_line = [
        None if f is None or s is None else f - s
        for f, s in zip(fast, slow)
    ]

    valid_macd = [
        value for value in macd_line if value is not None
    ]

    valid_signal = ema(valid_macd, SIGNAL_LENGTH)

    signal_line = [None] * len(values)
    valid_index = 0

    for i, value in enumerate(macd_line):
        if value is not None:
            signal_line[i] = valid_signal[valid_index]
            valid_index += 1

    return macd_line, signal_line


def crossover(previous_a, previous_b, current_a, current_b):
    if None in (previous_a, previous_b, current_a, current_b):
        return False

    return previous_a <= previous_b and current_a > current_b


def crossunder(previous_a, previous_b, current_a, current_b):
    if None in (previous_a, previous_b, current_a, current_b):
        return False

    return previous_a >= previous_b and current_a < current_b


def calculate_direction(candles):
    closes = [candle["close"] for candle in candles]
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

            if bearish:
                direction = -1

        directions.append(direction)

    return directions


def check_signals(symbol, candles_4h, candles_1h, candles_15m):
    if len(candles_4h) < 50:
        return []

    if len(candles_1h) < 50:
        return []

    if not candles_15m:
        return []

    direction_4h = calculate_direction(candles_4h)

    closes_1h = [candle["close"] for candle in candles_1h]
    macd_1h, signal_1h = macd(closes_1h)

    signals = []

    for i in range(1, len(candles_1h)):
        current_1h = candles_1h[i]
        previous_1h = candles_1h[i - 1]

        confirmation_time = current_1h["close_time"]

        # Find the latest confirmed 4H direction at this 1H close.
        direction = 0

        for j, candle_4h in enumerate(candles_4h):
            if candle_4h["close_time"] <= confirmation_time:
                direction = direction_4h[j]
            else:
                break

        bullish_1h = (
            crossover(
                macd_1h[i - 1],
                signal_1h[i - 1],
                macd_1h[i],
                signal_1h[i],
            )
            and macd_1h[i] is not None
            and macd_1h[i] < 0
        )

        bearish_1h = (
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

        if direction == 1 and bullish_1h:
            side = "BUY"

        elif direction == -1 and bearish_1h:
            side = "SELL"

        if side is None:
            continue

        # Alert on the first 15M candle after the 1H close.
        next_15m = next(
            (
                candle for candle in candles_15m
                if candle["time"] >= confirmation_time
            ),
            None,
        )

        if next_15m is None:
            continue

        alert_time = next_15m["close_time"]

        message = (
            f"{'🟢' if side == 'BUY' else '🔴'} "
            f"MTF MACD {side} OPPORTUNITY | {symbol} | "
            f"4H + 1H {'bullish' if side == 'BUY' else 'bearish'} "
            f"MACD confirmation"
        )

        signals.append({
            "symbol": symbol,
            "side": side,
            "confirmation_time": confirmation_time,
            "alert_time": alert_time,
            "message": message,
        })

    return signals
