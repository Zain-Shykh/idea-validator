"""Single-replica, bounded admission, rate and cache state."""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
from time import monotonic

from prometheus_client import Counter

from common.registry import BudgetConfig
from common.service import ApiError

CACHE = Counter("ideaval_tools_cache_requests_total", "Tool cache lookups", ["cache", "result"])
BUDGET_STOPS = Counter("ideaval_tools_budget_stops_total", "Tools budget denials")
TOKENS = Counter(
    "ideaval_tools_llm_tokens_total", "Measured provider tokens", ["model", "direction"]
)


class Cache[T]:
    def __init__(self, size: int, ttl: int) -> None:
        self.values: OrderedDict[str, tuple[float, T]] = OrderedDict()
        self.size = size
        self.ttl = ttl

    def get(self, key: str) -> T | None:
        value = self.values.get(key)
        if value is None:
            return None
        expiry, result = value
        if expiry <= monotonic():
            del self.values[key]
            return None
        self.values.move_to_end(key)
        return result

    def put(self, key: str, result: T) -> None:
        self.values[key] = (monotonic() + self.ttl, result)
        self.values.move_to_end(key)
        if len(self.values) > self.size:
            self.values.popitem(last=False)


class Rate:
    def __init__(self) -> None:
        self.next: dict[str, float] = {}

    def take(self, name: str, rpm: int) -> None:
        now = monotonic()
        if now < self.next.get(name, 0):
            raise ApiError(429, "RATE_LIMITED", "Wait before calling this provider or source")
        self.next[name] = now + 60 / rpm

    def defer(self, name: str, seconds: int) -> None:
        self.next[name] = max(self.next.get(name, 0), monotonic() + seconds)


class WindowRate:
    def __init__(self, seconds: int) -> None:
        self.calls: deque[float] = deque()
        self.seconds = seconds

    def check(self, limit: int) -> None:
        now = monotonic()
        while self.calls and self.calls[0] <= now - self.seconds:
            self.calls.popleft()
        if len(self.calls) >= limit:
            raise ApiError(429, "RATE_LIMITED", "Request window limit reached")

    def record(self) -> None:
        self.calls.append(monotonic())


@dataclass
class Charge:
    pages: int = 0
    steps: int = 0
    tokens: int = 0
    cost: float = 0

    def plus(self, other: Charge, factor: int = 1) -> Charge:
        return Charge(
            self.pages + other.pages * factor,
            self.steps + other.steps * factor,
            self.tokens + other.tokens * factor,
            self.cost + other.cost * factor,
        )


class Ledger:
    def __init__(self, budgets: BudgetConfig) -> None:
        self.runs: dict[str, Charge] = {}
        self.stopped: set[str] = set()
        caps = budgets.workflows.values()
        self.cap = Charge(
            min(x.max_pages for x in caps),
            min(x.max_steps for x in caps),
            min(x.max_tokens for x in caps),
            min(x.max_cost_usd for x in caps),
        )
        self.llm_cap = budgets.actions["llm_call"]

    def _run_over(self, charge: Charge) -> bool:
        cap = self.cap
        return (
            charge.pages > cap.pages or charge.steps > cap.steps
            or charge.tokens > cap.tokens or charge.cost > cap.cost + 1e-12
        )  # fmt: skip

    def _action_over(self, charge: Charge) -> bool:
        cap = self.llm_cap
        return (cap.max_tokens is not None and charge.tokens > cap.max_tokens) or (
            cap.max_cost_usd is not None and charge.cost > cap.max_cost_usd + 1e-12
        )

    def reserve(self, run: str, charge: Charge, *, llm: bool = False) -> None:
        if run not in self.runs and len(self.runs) >= 8192:
            raise ApiError(503, "LEDGER_FULL", "Tool budget ledger is at capacity")
        if run in self.stopped:
            self.deny()
        total = self.runs.get(run, Charge()).plus(charge)
        if self._run_over(total) or (llm and self._action_over(charge)):
            self.deny()
        self.runs[run] = total

    def settle(self, run: str, held: Charge, actual: Charge) -> None:
        total = self.runs[run].plus(held, -1).plus(actual)
        self.runs[run] = total
        if self._run_over(total) or self._action_over(actual):
            self.stopped.add(run)
            self.deny()

    @staticmethod
    def deny() -> None:
        BUDGET_STOPS.inc()
        raise ApiError(402, "BUDGET_EXCEEDED", "Tool budget exceeded")


def cache_metric(name: str, hit: bool) -> None:
    CACHE.labels(name, "hit" if hit else "miss").inc()
