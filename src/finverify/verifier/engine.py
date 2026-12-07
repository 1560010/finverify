"""Historical financial-fact verifier (SEC primary + FMP compare)."""

from __future__ import annotations

from finverify.claim_parser import classify_and_parse
from finverify.config import Settings
from finverify.data_quality import score_data_quality
from finverify.discrepancy import analyze_discrepancy
from finverify.evidence.sec import SecCompanyFactsClient
from finverify.fmp.base import FmpReader
from finverify.fmp.factory import create_fmp_reader
from finverify.logging_config import get_logger
from finverify.models import (
    ClaimType,
    DataQualityLevel,
    FiscalPeriod,
    MetricName,
    Verdict,
    VerificationResult,
)

logger = get_logger("verifier")

# Relative tolerance when comparing claimed value to SEC baseline.
CLAIM_SOFT = 0.02
CLAIM_HARD = 0.08


def verify_claim(
    claim: str,
    ticker: str,
    *,
    settings: Settings | None = None,
    sec_client: SecCompanyFactsClient | None = None,
    fmp_reader: FmpReader | None = None,
    fiscal_year: int | None = None,
) -> VerificationResult:
    cfg = settings or Settings.from_env()
    owns_sec = sec_client is None
    owns_fmp = fmp_reader is None
    sec = sec_client or SecCompanyFactsClient(cfg)
    fmp = fmp_reader or create_fmp_reader(cfg)

    try:
        parsed = classify_and_parse(
            claim,
            ticker=ticker,
            use_llm=cfg.llm_enabled,
            llm_model=cfg.llm_model,
        )
        if fiscal_year and parsed.period is None:
            parsed.period = FiscalPeriod(fiscal_year=fiscal_year, fiscal_period="FY")
        if parsed.period is None:
            # Default to most recent completed calendar-ish year hint from claim context:
            # leave unverifiable rather than guessing silently when metric known? Prefer FY2024 default note.
            parsed.period = FiscalPeriod(fiscal_year=2024, fiscal_period="FY")
            parsed.notes.append("No explicit period found; defaulting to FY2024 for MVP lookup.")

        if parsed.claim_type != ClaimType.HISTORICAL_FINANCIAL_FACT:
            quality = score_data_quality(sec_fact=None)
            return VerificationResult(
                claim=claim,
                ticker=ticker.upper(),
                claim_type=parsed.claim_type,
                verdict=Verdict.UNVERIFIABLE,
                parsed=parsed,
                data_quality=quality.model_copy(
                    update={
                        "summary": "Non-historical claim types are out of MVP verification scope.",
                        "level": DataQualityLevel.MEDIUM,
                        "issues": [],
                    }
                ),
                explanation=(
                    f"Claim classified as `{parsed.claim_type.value}`. "
                    "MVP verifies historical financial facts only."
                ),
            )

        if parsed.metric == MetricName.UNKNOWN:
            return VerificationResult(
                claim=claim,
                ticker=ticker.upper(),
                claim_type=parsed.claim_type,
                verdict=Verdict.UNVERIFIABLE,
                parsed=parsed,
                data_quality=score_data_quality(sec_fact=None).model_copy(
                    update={
                        "level": DataQualityLevel.MEDIUM,
                        "summary": "Could not identify a financial metric in the claim.",
                        "issues": [],
                    }
                ),
                explanation="Unable to map the claim to a supported metric (revenue, net income, etc.).",
            )

        assert parsed.period is not None
        logger.info(
            "Verifying %s %s for %s",
            ticker.upper(),
            parsed.metric.value,
            parsed.period.label(),
        )

        sec_fact = sec.get_fact(ticker, parsed.metric, parsed.period)
        fmp_fact = fmp.get_fact(ticker, parsed.metric, parsed.period)
        recent = sec.list_recent_values(ticker, parsed.metric, limit=4)
        balance = None
        try:
            balance = sec.balance_sheet_snapshot(ticker, parsed.period)
        except Exception as exc:
            logger.debug("Balance sheet snapshot skipped: %s", exc)

        quality = score_data_quality(
            sec_fact=sec_fact,
            balance_sheet=balance,
            recent_sec_values=recent,
            fmp_fact=fmp_fact,
        )
        discrepancies = analyze_discrepancy(sec_fact, fmp_fact)

        if quality.level == DataQualityLevel.LOW:
            verdict = Verdict.DATA_SOURCE_DOUBTFUL
            explanation = (
                "Data quality is Low; FinVerify marks the result as data-source-doubtful "
                "instead of forcing a true/false verdict. "
                + quality.summary
            )
        elif sec_fact is None:
            verdict = Verdict.UNVERIFIABLE
            explanation = "No SEC baseline fact found for this ticker/metric/period."
        elif parsed.claimed_value_usd is None:
            verdict = Verdict.PARTIALLY_SUPPORTED
            explanation = (
                f"SEC reports {parsed.metric.value} of {_fmt(sec_fact.value)} for "
                f"{parsed.period.label()}, but the claim did not include a numeric value to compare."
            )
        else:
            rel = _rel_diff(parsed.claimed_value_usd, sec_fact.value)
            if rel <= CLAIM_SOFT:
                verdict = Verdict.SUPPORTED
                explanation = (
                    f"Claimed value {_fmt(parsed.claimed_value_usd)} matches SEC "
                    f"{_fmt(sec_fact.value)} within {CLAIM_SOFT:.0%} "
                    f"(Δ={rel:.2%})."
                )
            elif rel <= CLAIM_HARD:
                verdict = Verdict.PARTIALLY_SUPPORTED
                explanation = (
                    f"Claimed value {_fmt(parsed.claimed_value_usd)} is close to SEC "
                    f"{_fmt(sec_fact.value)} (Δ={rel:.2%}) but outside the tight tolerance."
                )
            else:
                verdict = Verdict.NOT_SUPPORTED
                explanation = (
                    f"Claimed value {_fmt(parsed.claimed_value_usd)} diverges from SEC "
                    f"{_fmt(sec_fact.value)} (Δ={rel:.2%})."
                )

            # Cross-check nuance: if FMP disagrees materially with SEC, note partial caution
            # but do not flip Supported→Doubtful unless quality is Low (already handled).
            material_gap = any(n.code.endswith("material_gap") for n in discrepancies)
            if material_gap and verdict == Verdict.SUPPORTED:
                verdict = Verdict.PARTIALLY_SUPPORTED
                explanation += (
                    " SEC and FMP disagree materially; treating as partially supported pending "
                    "mapping/restatement review."
                )

        return VerificationResult(
            claim=claim,
            ticker=ticker.upper(),
            claim_type=parsed.claim_type,
            verdict=verdict,
            parsed=parsed,
            sec_fact=sec_fact,
            fmp_fact=fmp_fact,
            data_quality=quality,
            discrepancies=discrepancies,
            explanation=explanation,
        )
    finally:
        if owns_sec:
            sec.close()
        if owns_fmp:
            fmp.close()


def _rel_diff(a: float, b: float) -> float:
    if b == 0:
        return 0.0 if a == 0 else 1.0
    return abs(a - b) / abs(b)


def _fmt(value: float) -> str:
    abs_v = abs(value)
    if abs_v >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    if abs_v >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    return f"${value:,.2f}"
