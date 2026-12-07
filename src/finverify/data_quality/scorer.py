"""Accounting-identity and cross-period consistency checks."""

from __future__ import annotations

from finverify.logging_config import get_logger
from finverify.models import (
    DataQualityLevel,
    DataQualityReport,
    FinancialFact,
    QualityIssue,
)

logger = get_logger("data_quality")


def score_data_quality(
    *,
    sec_fact: FinancialFact | None,
    balance_sheet: dict[str, FinancialFact | None] | None = None,
    recent_sec_values: list[FinancialFact] | None = None,
    fmp_fact: FinancialFact | None = None,
    identity_tolerance: float = 0.02,
    jump_threshold: float = 0.80,
) -> DataQualityReport:
    """Score source reliability as High / Medium / Low.

    Rules (MVP):
    - Accounting identity Assets ≈ Liabilities + Equity → failure is severe.
    - Large YoY jumps without context → warning.
    - Missing critical SEC fact → Low.
    - Large SEC vs FMP gap is a discrepancy signal but alone does not force Low
      unless accompanied by identity failure or missing baseline.
    """
    issues: list[QualityIssue] = []
    checks: list[str] = []

    if sec_fact is None:
        issues.append(
            QualityIssue(
                code="missing_sec_baseline",
                severity="error",
                message="No SEC Company Facts observation found for the requested metric/period.",
            )
        )
        checks.append("sec_presence")
        return DataQualityReport(
            level=DataQualityLevel.LOW,
            issues=issues,
            checks_run=checks,
            summary="SEC baseline missing; treat sources as doubtful.",
        )

    checks.append("sec_presence")

    if balance_sheet:
        checks.append("accounting_identity")
        assets = balance_sheet.get("assets")
        liabilities = balance_sheet.get("liabilities")
        equity = balance_sheet.get("equity")
        if assets and liabilities and equity:
            rhs = liabilities.value + equity.value
            if assets.value == 0:
                rel = 1.0
            else:
                rel = abs(assets.value - rhs) / abs(assets.value)
            if rel > identity_tolerance:
                issues.append(
                    QualityIssue(
                        code="accounting_identity_break",
                        severity="error",
                        message=(
                            f"Assets ({assets.value:,.0f}) != Liabilities+Equity "
                            f"({rhs:,.0f}); relative gap {rel:.1%}."
                        ),
                    )
                )
            else:
                issues.append(
                    QualityIssue(
                        code="accounting_identity_ok",
                        severity="info",
                        message=f"Accounting identity holds within {identity_tolerance:.0%}.",
                    )
                )
        else:
            issues.append(
                QualityIssue(
                    code="accounting_identity_incomplete",
                    severity="warning",
                    message="Incomplete balance-sheet triad for identity check.",
                )
            )

    if recent_sec_values and len(recent_sec_values) >= 2:
        checks.append("cross_period_jump")
        # recent_sec_values expected newest-first
        newest = recent_sec_values[0].value
        prior = recent_sec_values[1].value
        if prior != 0:
            jump = abs(newest - prior) / abs(prior)
            if jump >= jump_threshold:
                issues.append(
                    QualityIssue(
                        code="cross_period_jump",
                        severity="warning",
                        message=(
                            f"Large period-to-period change detected "
                            f"({prior:,.0f} → {newest:,.0f}, {jump:.0%})."
                        ),
                    )
                )

    if fmp_fact is not None and sec_fact is not None:
        checks.append("sec_fmp_spread")
        if sec_fact.value != 0:
            spread = abs(sec_fact.value - fmp_fact.value) / abs(sec_fact.value)
            if spread > 0.05:
                issues.append(
                    QualityIssue(
                        code="sec_fmp_spread",
                        severity="warning",
                        message=(
                            f"SEC vs FMP relative difference is {spread:.1%} "
                            f"(SEC={sec_fact.value:,.0f}, FMP={fmp_fact.value:,.0f})."
                        ),
                    )
                )

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]

    if errors:
        level = DataQualityLevel.LOW
        summary = "One or more critical quality checks failed."
    elif len(warnings) >= 2:
        level = DataQualityLevel.MEDIUM
        summary = "Multiple consistency warnings; use evidence cautiously."
    elif warnings:
        level = DataQualityLevel.MEDIUM
        summary = "Minor consistency warnings present."
    else:
        level = DataQualityLevel.HIGH
        summary = "SEC baseline present; no material quality issues detected."

    logger.info("Data quality=%s (%s)", level.value, summary)
    return DataQualityReport(
        level=level,
        issues=issues,
        checks_run=checks,
        summary=summary,
    )
