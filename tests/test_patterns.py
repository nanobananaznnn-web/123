from app.patterns import p1_blow_off, p2_volume_climax, p3_failed_breakout, p4_structure_break, p5_breakdown_retest


def make_candle(open_, high, low, close, volume=1):
    return {"open": open_, "high": high, "low": low, "close": close, "volume": volume}


def test_p1_blow_off():
    candles = []
    price = 1.0
    for _ in range(12):
        price *= 1.02
        candles.append(make_candle(price * 0.95, price * 1.05, price * 0.9, price, volume=10))
    result = p1_blow_off(candles, move_threshold=15, wick_ratio=0.5, wick_percent=0.5)
    assert result.triggered


def test_p2_volume_climax():
    candles = [make_candle(1, 1.1, 0.9, 1, volume=10) for _ in range(120)]
    candles[-4] = make_candle(1, 2, 1, 1.5, volume=1000)
    candles[-3] = make_candle(1, 1.5, 1, 1.1, volume=100)
    candles[-2] = make_candle(1, 1.4, 1, 1.1, volume=100)
    candles[-1] = make_candle(1, 1.3, 1, 1.1, volume=100)
    result = p2_volume_climax(candles)
    assert result.triggered


def test_p3_failed_breakout():
    candles = [make_candle(1, 1.1, 0.9, 1, volume=10) for _ in range(31)]
    candles.append(make_candle(1, 1.5, 0.9, 1.05, volume=10))
    result = p3_failed_breakout(candles)
    assert result.triggered


def test_p4_structure_break():
    candles = [make_candle(1, 1.1, 0.9, 1, volume=10) for _ in range(20)]
    candles.append(make_candle(1, 1.1, 0.5, 0.6, volume=10))
    result = p4_structure_break(candles)
    assert result.triggered


def test_p5_breakdown_retest():
    candles = []
    for _ in range(25):
        candles.append(make_candle(1, 1.1, 0.9, 1, volume=10))
    candles.append(make_candle(1, 1.05, 0.8, 0.85, volume=10))
    for _ in range(6):
        candles.append(make_candle(0.9, 0.95, 0.8, 0.9, volume=10))
    candles.append(make_candle(0.9, 1.0, 0.85, 0.88, volume=10))
    result = p5_breakdown_retest(candles, retest_delta=1, break_window_candles_min=2, break_window_candles_max=10)
    assert result.triggered
