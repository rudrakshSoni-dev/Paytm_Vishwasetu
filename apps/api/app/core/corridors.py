"""Static corridor reference data: India → the six supported destinations."""

from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    name: str
    lat: float
    lng: float


@dataclass(frozen=True)
class Corridor:
    currency: str
    country: str  # ISO-3166 alpha-2
    country_name: str
    hub: City


CURRENCIES: tuple[str, ...] = ("USD", "GBP", "CAD", "AUD", "AED", "EUR")

INDIA_ORIGINS: tuple[City, ...] = (
    City("Mumbai", 19.0760, 72.8777),
    City("Delhi", 28.6139, 77.2090),
    City("Bengaluru", 12.9716, 77.5946),
)

CORRIDORS: dict[str, Corridor] = {
    "USD": Corridor("USD", "US", "United States", City("New York", 40.7128, -74.0060)),
    "GBP": Corridor("GBP", "GB", "United Kingdom", City("London", 51.5074, -0.1278)),
    "CAD": Corridor("CAD", "CA", "Canada", City("Toronto", 43.6532, -79.3832)),
    "AUD": Corridor("AUD", "AU", "Australia", City("Sydney", -33.8688, 151.2093)),
    "AED": Corridor("AED", "AE", "United Arab Emirates", City("Dubai", 25.2048, 55.2708)),
    "EUR": Corridor("EUR", "DE", "Germany", City("Frankfurt", 50.1109, 8.6821)),
}

COUNTRY_TO_CURRENCY: dict[str, str] = {c.country: c.currency for c in CORRIDORS.values()}


def corridor_for(currency: str) -> Corridor:
    try:
        return CORRIDORS[currency.upper()]
    except KeyError as exc:
        raise ValueError(f"Unsupported currency: {currency}") from exc
