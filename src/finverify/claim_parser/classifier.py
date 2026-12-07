"""Rule-based claim classifier with optional LLM assist via litellm."""

from __future__ import annotations

import re
from typing import Any

from finverify.logging_config import get_logger
from finverify.models import ClaimParseResult, ClaimType, FiscalPeriod, MetricName

logger = get_logger("claim_parser")

METRIC_PATTERNS: list[tuple[MetricName, re.Pattern[str]]] = [
    (MetricName.REVENUE, re.compile(r"\b(revenue|sales|net\s+sales|top\s+line)\b", re.IGNORECASE)),
    (MetricName.NET_INCOME, re.compile(r"\b(net\s+income|net\s+profit|net\s+earnings|bottom\s+line)\b", re.IGNORECASE)),
    (MetricName.OPERATING_INCOME, re.compile(r"\b(operating\s+income|operating\s+profit|op\s+income)\b", re.IGNORECASE)),
    (MetricName.TOTAL_ASSETS, re.compile(r"\b(total\s+assets|assets)\b", re.IGNORECASE)),
    (MetricName.TOTAL_LIABILITIES, re.compile(r"\b(total\s+liabilities|liabilities)\b", re.IGNORECASE)),
    (MetricName.STOCKHOLDERS_EQUITY, re.compile(r"\b(stockholders['’]?\s+equity|shareholders['’]?\s+equity|equity)\b", re.IGNORECASE)),
    (MetricName.EPS_DILUTED, re.compile(r"\b(eps|earnings\s+per\s+share)\b", re.IGNORECASE)),
]

FORECAST_HINTS = re.compile(
    r"\b(will|expect|forecast|guidance|projected|predict|target|outlook|estimate)\b",
    re.IGNORECASE,
)
MARKET_SHARE_HINTS = re.compile(r"\b(market\s+share|share\s+of\s+market)\b", re.IGNORECASE)
MEDIA_HINTS = re.compile(r"\b(according\s+to|reported\s+by|bloomberg|reuters|wsj|cnbc)\b", re.IGNORECASE)
RUMOR_HINTS = re.compile(r"\b(rumor|allegedly|sources\s+say|unconfirmed)\b", re.IGNORECASE)
HISTORICAL_HINTS = re.compile(
    r"\b(reported|was|were|posted|generated|recorded|fy\s*\d{2,4}|fiscal\s+\d{4}|in\s+20\d{2}|q[1-4]\s*20\d{2})\b",
    re.IGNORECASE,
)

VALUE_PATTERN = re.compile(
    r"""
    (?P<approx>~|about|around|approximately|roughly)?\s*
    \$?\s*
    (?P<num>\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)
    \s*
    (?P<scale>billion|bn|million|mn|m|trillion|tn|b)?
    \b
    """,
    re.IGNORECASE | re.VERBOSE,
)

YEAR_PATTERN = re.compile(
    r"(?:fy\s*['’]?(?P<fy2>\d{2})\b)|(?:fy\s*(?P<fy4>20\d{2}))|(?:fiscal(?:\s+year)?\s+(?P<fiscal>20\d{2}))|(?:(?:in|for|during)\s+(?P<year>20\d{2}))",
    re.IGNORECASE,
)
QUARTER_PATTERN = re.compile(r"\b(q[1-4])\s*(?:of\s+)?(20\d{2})?\b", re.IGNORECASE)


def classify_and_parse(
    claim: str,
    *,
    ticker: str | None = None,
    use_llm: bool = False,
    llm_model: str | None = None,
) -> ClaimParseResult:
    claim_type = _classify_type(claim)
    metric = _detect_metric(claim)
    period = _detect_period(claim)
    value_usd, unit, raw_value = _detect_value(claim)

    notes: list[str] = []
    confidence = 0.55
    if claim_type == ClaimType.HISTORICAL_FINANCIAL_FACT:
        confidence += 0.15
    if metric != MetricName.UNKNOWN:
        confidence += 0.15
    if period is not None:
        confidence += 0.1
    if value_usd is not None:
        confidence += 0.1

    if use_llm:
        llm_result = _llm_assist(claim, ticker=ticker, model=llm_model)
        if llm_result:
            notes.append("LLM assist applied")
            claim_type = ClaimType(llm_result.get("claim_type", claim_type.value))
            if llm_result.get("metric"):
                try:
                    metric = MetricName(llm_result["metric"])
                except ValueError:
                    pass
            if llm_result.get("fiscal_year") and period is None:
                period = FiscalPeriod(
                    fiscal_year=int(llm_result["fiscal_year"]),
                    fiscal_period=str(llm_result.get("fiscal_period") or "FY"),
                )
            if llm_result.get("claimed_value_usd") is not None and value_usd is None:
                value_usd = float(llm_result["claimed_value_usd"])
            confidence = max(confidence, float(llm_result.get("confidence", confidence)))

    if claim_type != ClaimType.HISTORICAL_FINANCIAL_FACT:
        notes.append(
            f"Claim typed as {claim_type.value}; MVP verifier focuses on historical financial facts."
        )

    return ClaimParseResult(
        raw_claim=claim,
        claim_type=claim_type,
        ticker=ticker.upper() if ticker else None,
        metric=metric,
        claimed_value=raw_value,
        claimed_unit=unit,
        claimed_value_usd=value_usd,
        period=period,
        confidence=min(confidence, 0.99),
        notes=notes,
    )


def _classify_type(claim: str) -> ClaimType:
    if RUMOR_HINTS.search(claim):
        return ClaimType.RUMOR
    if MARKET_SHARE_HINTS.search(claim):
        return ClaimType.MARKET_SHARE
    if FORECAST_HINTS.search(claim) and not HISTORICAL_HINTS.search(claim):
        return ClaimType.ANALYST_FORECAST
    if MEDIA_HINTS.search(claim) and _detect_metric(claim) == MetricName.UNKNOWN:
        return ClaimType.MEDIA_REPORT
    if _detect_metric(claim) != MetricName.UNKNOWN and (
        HISTORICAL_HINTS.search(claim)
        or _detect_period(claim) is not None
        or _detect_value(claim)[0] is not None
    ):
        return ClaimType.HISTORICAL_FINANCIAL_FACT
    if _detect_metric(claim) != MetricName.UNKNOWN:
        return ClaimType.HISTORICAL_FINANCIAL_FACT
    return ClaimType.UNKNOWN


def _detect_metric(claim: str) -> MetricName:
    for metric, pattern in METRIC_PATTERNS:
        if pattern.search(claim):
            return metric
    return MetricName.UNKNOWN


def _detect_period(claim: str) -> FiscalPeriod | None:
    quarter = QUARTER_PATTERN.search(claim)
    year_match = YEAR_PATTERN.search(claim)

    fiscal_year: int | None = None
    fiscal_period = "FY"

    if year_match:
        for key in ("fy4", "fiscal", "year"):
            if year_match.group(key):
                fiscal_year = int(year_match.group(key))
                break
        if fiscal_year is None and year_match.group("fy2"):
            fiscal_year = 2000 + int(year_match.group("fy2"))

    if quarter:
        fiscal_period = quarter.group(1).upper()
        if quarter.group(2):
            fiscal_year = int(quarter.group(2))

    if fiscal_year is None:
        return None
    return FiscalPeriod(fiscal_year=fiscal_year, fiscal_period=fiscal_period)


def _detect_value(claim: str) -> tuple[float | None, str | None, float | None]:
    match = VALUE_PATTERN.search(claim)
    if not match:
        return None, None, None
    num = float(match.group("num").replace(",", ""))
    scale = (match.group("scale") or "").lower()
    multiplier = 1.0
    unit = "USD"
    if scale in {"billion", "bn", "b"}:
        multiplier = 1_000_000_000
        unit = "billion USD"
    elif scale in {"million", "mn", "m"}:
        multiplier = 1_000_000
        unit = "million USD"
    elif scale in {"trillion", "tn"}:
        multiplier = 1_000_000_000_000
        unit = "trillion USD"
    return num * multiplier, unit, num


def _llm_assist(claim: str, *, ticker: str | None, model: str | None) -> dict[str, Any] | None:
    try:
        import json

        from litellm import completion
    except Exception as exc:  # pragma: no cover - optional path
        logger.warning("LLM assist unavailable: %s", exc)
        return None

    prompt = (
        "Extract structured fields from this US equity financial claim as JSON with keys "
        "claim_type, metric, fiscal_year, fiscal_period, claimed_value_usd, confidence. "
        f"Ticker hint: {ticker}. Claim: {claim}"
    )
    try:
        response = completion(
            model=model or "gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        content = response["choices"][0]["message"]["content"]
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            return json.loads(content[start : end + 1])
    except Exception as exc:  # pragma: no cover
        logger.warning("LLM assist failed: %s", exc)
    return None
