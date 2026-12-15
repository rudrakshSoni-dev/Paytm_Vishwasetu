"""Rate-provider abstraction shared by the finance engine and the FX service (no DB imports)."""

from collections.abc import Mapping
from decimal import Decimal
from typing import Protocol


class RateProvider(Protocol):
    """Returns INR per one unit of `currency`. INR itself is always 1."""

    def inr_per_unit(self, currency: str) -> Decimal: ...


class InMemoryRateProvider:
    """A fixed snapshot of rates — used in tests and as the hand-off format from the DB service."""

    def __init__(self, rates: Mapping[str, Decimal | str | int]):
        self._rates = {k.upper(): Decimal(str(v)) for k, v in rates.items()}
        self._rates["INR"] = Decimal(1)

    def inr_per_unit(self, currency: str) -> Decimal:
        try:
            return self._rates[currency.upper()]
        except KeyError as exc:
            raise ValueError(f"No rate available for {currency}") from exc

    def as_dict(self) -> dict[str, Decimal]:
        return dict(self._rates)
