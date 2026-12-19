from dataclasses import dataclass
from typing import Any

@dataclass
class Usage:
    new_input: int = 0
    cache_write: int = 0
    cache_read: int = 0
    output: int = 0

    @classmethod
    def from_api(cls, u: Any) -> "Usage":
        return cls(
            new_input = u.input_tokens or 0,
            cache_write = getattr(u, "cache_creation_input_tokens", 0) or 0,
            cache_read=getattr(u, "cache_read_input_tokens", 0) or 0,
            output=u.output_tokens or 0,
        )

    def add(self, other: "Usage") -> None:
        self.new_input += other.new_input
        self.cache_write += other.cache_write
        self.cache_read += other.cache_read
        self.output += other.output

    @property
    def total_input(self) -> int:
        return self.new_input + self.cache_write + self.cache_read

    @property
    def hit_rate(self) -> float:
        """Share of all input tokens that were served from the cache."""
        return self.cache_read / self.total_input if self.total_input else 0.0

    def __str__(self) -> str:
        return (
            f"new_in={self.new_input} cache_write={self.cache_write} cache_read={self.cache_read} "
            f"out={self.output} hit_rate={self.hit_rate:.0%}"
         )