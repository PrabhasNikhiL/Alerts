
FAST_LENGTH = 12
SLOW_LENGTH = 26
SIGNAL_LENGTH = 9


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

        # Binance candle timestamps are in milliseconds.
        # The next 15-minute candle opens one millisecond
        # after the previous candle's close timestamp.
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
            "confirmation_time": confirmation_time,
            "alert_time": alert_time,
            "message": message,
        })

    return signals
