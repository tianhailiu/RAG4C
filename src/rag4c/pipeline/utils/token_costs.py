"""Estimate OpenAI API costs from per-response usage at published USD rates."""

from collections import Counter
from decimal import Decimal
import os
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from graphrag_llm.metrics import register_metrics_processor, register_metrics_store
from graphrag_llm.metrics.default_metrics_processor import DefaultMetricsProcessor
from graphrag_llm.metrics.memory_metrics_store import MemoryMetricsStore


# OpenAI Standard pricing, checked 2026-12-01. Rates are USD per million tokens.
PRICING_URL = "https://developers.openai.com/api/docs/pricing"
OPENAI_RATES = {
    "gpt-6.2-sol": {
        "uncached_input": Decimal("2"),
        "cached_input": Decimal("0.10"),
        "cache_write_30m": Decimal("2.50"),
        "cache_write_12h": Decimal("5"),
        "output": Decimal("10"),
    },
    "gpt-6-luna": {
        "uncached_input": Decimal("0.10"),
        "cached_input": Decimal("0.01"),
        "cache_write_30m": Decimal("0.125"),
        "cache_write_12h": Decimal("0.25"),  # twice the listed Flex rate, as for the other models
        "output": Decimal("0.50"),
    },
    "text-embedding-3-small": {"uncached_input": Decimal("0.02")},
    "text-embedding-3-large": {"uncached_input": Decimal("0.13")},
}
LONG_CONTEXT_THRESHOLD = 272_000
LONG_CONTEXT_MODELS = {"gpt-6.2-sol", "gpt-6-luna"}  # above it: input and cache x2, output x1.5
METRICS_TYPE = "rag4c_token_costs"
REPORT_HEADING = "API token costs (USD, estimated)"
COST_METRIC_FIELDS = {"responses_with_cost", "input_cost", "output_cost", "total_cost"}


def _rates(model_id: str, prompt_tokens: int) -> dict[str, Decimal]:
    model = model_id.removeprefix("openai/")
    rates = OPENAI_RATES.get(model, {}) if model_id.startswith("openai/") else {}
    if model in LONG_CONTEXT_MODELS and prompt_tokens > LONG_CONTEXT_THRESHOLD:
        return {kind: rate * (Decimal("1.5") if kind == "output" else 2) for kind, rate in rates.items()}
    return rates


class TokenCosts:
    """Track billed response usage for one pipeline run."""

    def __init__(self) -> None:
        self._models: dict[str, Counter] = {}
        self._lock = Lock()

    def record(
        self, model_id: str, usage: dict | None, *, api_base: str | None = None,
        service_tier: str | None = None,
    ) -> dict[str, Decimal] | None:
        usage = usage or {}
        prompt = usage.get("prompt_tokens") or 0
        output = usage.get("completion_tokens") or 0
        details = usage.get("prompt_tokens_details") or {}
        cached = details.get("cached_tokens") or 0
        writes = details.get("cache_write_tokens") or 0
        long_writes = (details.get("cache_write_tokens_details") or {}).get("ttl_12h_tokens") or 0
        tokens = {
            "uncached_input": prompt - cached - writes,
            "cached_input": cached,
            "cache_write_30m": writes - long_writes,
            "cache_write_12h": long_writes,
            "output": output,
        }
        endpoint = urlsplit(api_base) if api_base else None
        uses_openai_endpoint = endpoint is None or (endpoint.scheme, endpoint.hostname) == ("https", "api.openai.com")
        rates = _rates(model_id, prompt) if uses_openai_endpoint else {}
        priced = (
            bool(usage and rates)
            and service_tier in (None, "default", "standard")
            and all(count >= 0 and (not count or kind in rates) for kind, count in tokens.items())
        )
        costs = (
            {kind: count * rates.get(kind, Decimal(0)) / 1_000_000 for kind, count in tokens.items()}
            if priced else None
        )
        reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        with self._lock:
            totals = self._models.setdefault(model_id, Counter())
            totals.update(tokens)
            totals.update(reasoning=reasoning)  # part of the output tokens, for reasoning models
            totals.update(responses=1, unpriced_responses=int(not priced))
            if costs is not None:
                totals["known_cost"] += sum(costs.values())
        return costs

    def summary(self, *, note: str | None = None) -> dict:
        models = {}
        responses = 0
        unpriced = 0
        known_cost = Decimal(0)
        with self._lock:
            for model_id, totals in sorted(self._models.items()):
                count = totals["responses"]
                missing = totals["unpriced_responses"]
                subtotal = totals["known_cost"]
                known_cost += subtotal
                responses += count
                unpriced += missing
                prompt = sum(totals[kind] for kind in ("uncached_input", "cached_input", "cache_write_30m", "cache_write_12h"))
                model = {
                    "responses": count,
                    "unpriced_responses": missing,
                    "prompt_tokens": prompt,
                    "completion_tokens": totals["output"],
                    "reasoning_tokens": totals["reasoning"],
                    "total_tokens": prompt + totals["output"],
                    "uncached_input_tokens": totals["uncached_input"],
                    "cached_input_tokens": totals["cached_input"],
                    "cache_write_30m_tokens": totals["cache_write_30m"],
                    "cache_write_12h_tokens": totals["cache_write_12h"],
                    "known_cost": float(subtotal),
                    "total_cost": None if missing else float(subtotal),
                    "cost_per_response": None if missing else float(subtotal / count),
                }
                if missing < count:
                    model["standard_prices_usd_per_million_tokens"] = {
                        kind: float(rate) for kind, rate in _rates(model_id, 0).items()
                    }
                    if model_id.removeprefix("openai/") in LONG_CONTEXT_MODELS:
                        model["long_context_threshold_tokens"] = LONG_CONTEXT_THRESHOLD
                        model["long_context_prices_usd_per_million_tokens"] = {
                            kind: float(rate) for kind, rate in _rates(model_id, LONG_CONTEXT_THRESHOLD + 1).items()
                        }
                models[model_id] = model
        complete = not unpriced and note is None
        return {
            "currency": "USD",
            "pricing_source": PRICING_URL,
            "responses": responses,
            "unpriced_responses": unpriced,
            "known_cost": float(known_cost),
            "total_cost": float(known_cost) if complete else None,
            "cost_per_response": float(known_cost / responses) if complete and responses else None,
            "models": models,
            **({"note": note} if note else {}),
        }


class _CostMetricsProcessor(DefaultMetricsProcessor):
    def __init__(self, *, token_costs: TokenCosts, **kwargs) -> None:
        super().__init__(**kwargs)
        self._token_costs = token_costs

    def process_metrics(self, *, model_config, metrics, input_args, response) -> None:
        super().process_metrics(
            model_config=model_config, metrics=metrics, input_args=input_args, response=response,
        )
        model = getattr(response, "model", None) or model_config.model
        usage = getattr(response, "usage", None)
        costs = self._token_costs.record(
            f"{model_config.model_provider}/{model}", usage.model_dump() if usage else None,
            api_base=model_config.api_base or os.getenv("OPENAI_API_BASE") or os.getenv("OPENAI_BASE_URL"),
            service_tier=getattr(response, "service_tier", None),
        )
        if costs is None:
            for name in COST_METRIC_FIELDS:
                metrics.pop(name, None)
            return
        total_cost = sum(costs.values())
        metrics["responses_with_cost"] = 1
        metrics["output_cost"] = float(costs["output"])
        metrics["total_cost"] = float(total_cost)
        metrics["input_cost"] = float(total_cost - costs["output"])


class _CostMetricsStore(MemoryMetricsStore):
    def update_metrics(self, *, metrics) -> None:
        # GraphRAG restores the original request metrics from its local cache.
        # A local cache hit incurs no new API charge.
        if metrics.get("cached_responses"):
            metrics = {name: value for name, value in metrics.items() if name not in COST_METRIC_FIELDS}
        super().update_metrics(metrics=metrics)


register_metrics_processor(METRICS_TYPE, _CostMetricsProcessor)
register_metrics_store(METRICS_TYPE, _CostMetricsStore, scope="singleton")


def format_cost_report(summary: dict) -> str:
    def money(value: float | None) -> str:
        return f"${value:.8f}" if value is not None else "unavailable"

    lines = [REPORT_HEADING]
    for name, model in summary["models"].items():
        lines.append(f"  {name}: {model['responses']} API responses")
        lines.append(
            f"    Tokens: {model['prompt_tokens']} input, {model['completion_tokens']} output, "
            f"{model['cached_input_tokens']} cache reads, "
            f"{model['cache_write_30m_tokens'] + model['cache_write_12h_tokens']} cache writes"
        )
        prices = model.get("standard_prices_usd_per_million_tokens", {})
        if prices:
            rate_text = ", ".join(f"{kind.replace('_', ' ')} ${rate:.3f}" for kind, rate in prices.items())
            lines.append(f"    Standard prices per million tokens: {rate_text}")
        lines.append(f"    Cost per response: {money(model['cost_per_response'])}")
        lines.append(f"    Total cost: {money(model['total_cost'])}")
    lines.append(f"  Total API cost: {money(summary['total_cost'])}")
    if summary["total_cost"] is None:
        lines.append(f"  Known API cost subtotal: {money(summary['known_cost'])}")
    if summary.get("note"):
        lines.append(f"  {summary['note']}")
    return "\n".join(lines)


def write_cost_report(report_path: Path, cost_report: str) -> None:
    if report_path.is_file():
        existing, _, _ = report_path.read_text(encoding="utf-8").partition(f"\n\n{REPORT_HEADING}\n")
        report_path.write_text(f"{existing.rstrip()}\n\n{cost_report}\n", encoding="utf-8")
