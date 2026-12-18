"""ch12_ops/budget.py: a daily token cap the model cannot raise."""
from dataclasses import dataclass


@dataclass
class TokenBudget:
    agent: str
    daily_limit: int
    used: int = 0

    def charge(self, tokens: int) -> None:
        if self.used + tokens > self.daily_limit:
            raise RuntimeError(
                f"{self.agent}: {self.used + tokens} would exceed "
                f"{self.daily_limit}")
        self.used += tokens
