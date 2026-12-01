from decimal import Decimal

import pytest

from rag4c.pipeline.utils.token_costs import OPENAI_RATES, TokenCosts, format_cost_report


def test_luna_costs():
    costs = TokenCosts()
    got = costs.record("openai/gpt-6-luna", {
        "prompt_tokens": 100_000, "completion_tokens": 10_000,
        "prompt_tokens_details": {"cached_tokens": 20_000, "cache_write_tokens": 30_000},
    })
    # 50k uncached at 0.10, 20k cached at 0.01, 30k written at 0.125, 10k output at 0.50
    assert sum(got.values()) == Decimal("0.005") + Decimal("0.0002") + Decimal("0.00375") + Decimal("0.005")
    assert "cache write 30m $0.125" in format_cost_report(costs.summary())


@pytest.mark.parametrize("model", ["gpt-6.2-sol", "gpt-6-luna"])
def test_long_context(model):
    usage = {"prompt_tokens": 272_001, "completion_tokens": 1_000_000}
    got = TokenCosts().record(f"openai/{model}", usage)
    rates = OPENAI_RATES[model]
    assert got["uncached_input"] == 2 * 272_001 * rates["uncached_input"] / 1_000_000
    assert got["output"] == Decimal("1.5") * rates["output"]


def test_model_without_prices_is_unpriced():
    assert TokenCosts().record("openai/other", {"prompt_tokens": 1, "completion_tokens": 1}) is None
