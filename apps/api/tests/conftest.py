import pytest

from app.finance.engine import rule_params_from_rules
from app.fx.rates import InMemoryRateProvider
from app.rules.seed_data import RULES


@pytest.fixture
def params():
    return rule_params_from_rules(RULES)


@pytest.fixture
def rates():
    return InMemoryRateProvider(
        {"USD": "88", "GBP": "100", "EUR": "100", "CAD": "64", "AUD": "58", "AED": "24"}
    )
