from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class PatternResult:
    name: str
    triggered: bool
    meta: dict


def _candle_metrics(candle: dict) -> dict:
    open_ = candle["open"]
    close = candle["close"]
    high = candle["high"]
    low = candle["low"]
    wick_upper = high - max(open_, close)
    wick_lower = min(open_, close) - low
    body = abs(close - open_)
    range_ = high - low
    return {
        "wick_upper": wick_upper,
        "wick_lower": wick_lower,
        "body": body,
        "range": range_,
        "wick_upper_percent": (wick_upper / close) * 100 if close else 0,
    }


def price_move_percent(candles: List[dict], lookback: int) -> float:
    if len(candles) < lookback + 1:
        return 0.0
    start = candles[-(lookback + 1)]["close"]
    end = candles[-1]["close"]
    if start == 0:
        return 0.0
    return ((end - start) / start) * 100


def p1_blow_off(candles: List[dict], move_threshold: float, wick_ratio: float, wick_percent: float) -> PatternResult:
    if len(candles) < 12:
        return PatternResult("P1", False, {})
    move_1h = price_move_percent(candles, 12)
    move_4h = price_move_percent(candles, 48)
    metrics = _candle_metrics(candles[-1])
    condition = (
        (move_1h >= move_threshold or move_4h >= move_threshold * 2)
        and metrics["body"] > 0
        and metrics["wick_upper"] >= wick_ratio * metrics["body"]
        and metrics["wick_upper_percent"] >= wick_percent
        and candles[-1]["close"] <= candles[-1]["high"] * (1 - 0.005)
    )
    return PatternResult("P1", condition, {"move_1h": move_1h, "move_4h": move_4h})


def p2_volume_climax(candles: List[dict]) -> PatternResult:
    if len(candles) < 124:
        return PatternResult("P2", False, {})
    current_idx = -4
    current = candles[current_idx]
    recent = candles[-124:]
    volumes = sorted([c["volume"] for c in recent])
    threshold_index = max(int(len(volumes) * 0.95) - 1, 0)
    threshold = volumes[threshold_index]
    high_window = max(c["high"] for c in candles[current_idx - 60:current_idx + 1])
    next_vol = sum(c["volume"] for c in candles[current_idx + 1 : current_idx + 4])
    condition = current["volume"] >= threshold and current["high"] >= high_window and next_vol <= current["volume"] * 0.6
    return PatternResult("P2", condition, {"threshold": threshold})


def p3_failed_breakout(candles: List[dict]) -> PatternResult:
    if len(candles) < 32:
        return PatternResult("P3", False, {})
    current = candles[-1]
    prev_high = max(c["high"] for c in candles[-31:-1])
    metrics = _candle_metrics(current)
    condition = current["high"] > prev_high and current["close"] < prev_high and metrics["wick_upper_percent"] >= 1
    return PatternResult("P3", condition, {"prev_high": prev_high})


def p4_structure_break(candles: List[dict]) -> PatternResult:
    if len(candles) < 21:
        return PatternResult("P4", False, {})
    support = min(c["low"] for c in candles[-21:-1])
    current = candles[-1]
    condition = current["close"] < support
    return PatternResult("P4", condition, {"support": support})


def find_break_level(candles: List[dict]) -> Optional[float]:
    if len(candles) < 25:
        return None
    for idx in range(len(candles) - 1, 20, -1):
        window_support = min(c["low"] for c in candles[idx - 20 : idx])
        if candles[idx]["close"] < window_support:
            return window_support
    return None


def p5_breakdown_retest(
    candles: List[dict],
    retest_delta: float,
    break_window_candles_min: int,
    break_window_candles_max: int,
) -> PatternResult:
    if len(candles) < break_window_candles_max + 5:
        return PatternResult("P5", False, {})
    break_level = None
    start = len(candles) - break_window_candles_min
    end = len(candles) - break_window_candles_max - 1
    for idx in range(start, end, -1):
        if idx <= 20:
            break
        support = min(c["low"] for c in candles[idx - 20 : idx])
        if candles[idx]["close"] < support:
            break_level = support
            break
    if not break_level:
        return PatternResult("P5", False, {})
    current = candles[-1]
    delta = retest_delta / 100
    upper = break_level * (1 + delta)
    lower = break_level * (1 - delta)
    retest = lower <= current["high"] <= upper
    bearish = current["close"] < current["open"] and current["close"] < break_level
    return PatternResult("P5", retest and bearish, {"break_level": break_level})


PATTERN_FUNCS = {
    "P1": p1_blow_off,
    "P2": p2_volume_climax,
    "P3": p3_failed_breakout,
    "P4": p4_structure_break,
    "P5": p5_breakdown_retest,
}
