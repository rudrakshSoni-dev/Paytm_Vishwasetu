from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer

# Money and rates travel as strings so no precision is lost in JSON.
DecimalStr = Annotated[
    Decimal, PlainSerializer(lambda v: str(v), return_type=str, when_used="json")
]

SIMULATED_DISCLAIMER = (
    "Simulated data for demonstration only. Rates are synthetic, not market quotes; "
    "VishwaSetu does not execute transfers."
)
