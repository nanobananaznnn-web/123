from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class SignalDecision:
    score: int
    patterns: List[str]
    signal_type: Optional[str]


def score_patterns(patterns: Dict[str, bool]) -> SignalDecision:
    scoring_map = {
        "P1": 2,
        "P2": 2,
        "P3": 2,
        "P4": 2,
        "P5": 4,
        "P6": 2,
        "P7": 1,
    }
    score = sum(scoring_map[name] for name, triggered in patterns.items() if triggered)
    triggered_patterns = [name for name, triggered in patterns.items() if triggered]
    return SignalDecision(score=score, patterns=triggered_patterns, signal_type=None)
