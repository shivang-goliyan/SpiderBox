from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Any


@dataclass
class Field:
    css: str | None = None
    xpath: str | None = None
    attr: str | None = None
    processors: list[Callable[[Any], Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.css and not self.xpath:
            raise ValueError("Field needs at least one selector (css or xpath)")
