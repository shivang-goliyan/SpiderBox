from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SignalCheck:
    """Single check — a name/key and a regex pattern to match against."""
    name: str
    pattern: re.Pattern[str]
    weight: float = 1.0


@dataclass(frozen=True)
class SystemSignature:
    system: str
    header_checks: list[SignalCheck] = field(default_factory=list)
    cookie_checks: list[SignalCheck] = field(default_factory=list)
    body_checks: list[SignalCheck] = field(default_factory=list)

    @property
    def max_score(self) -> float:
        return sum(
            c.weight
            for c in self.header_checks + self.cookie_checks + self.body_checks
        )


def _sig(name: str, pattern: str, weight: float = 1.0) -> SignalCheck:
    return SignalCheck(name=name, pattern=re.compile(pattern, re.IGNORECASE), weight=weight)


SIGNATURES: list[SystemSignature] = []
