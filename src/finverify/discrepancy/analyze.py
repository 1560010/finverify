"""Explain differences between SEC and FMP observations."""

from __future__ import annotations

from finverify.models import DiscrepancyNote, FinancialFact


def analyze_discrepancy(
    sec_fact: FinancialFact | None,
    fmp_fact: FinancialFact | None,
    *,
    soft_tolerance: float = 0.01,
    hard_tolerance: float = 0.05,
) -> list[DiscrepancyNote]:
    notes: list[DiscrepancyNote] = []
    if sec_fact is None or fmp_fact is None:
        if sec_fact is None and fmp_fact is not None:
            notes.append(
                DiscrepancyNote(
                    code="sec_missing",
                    message="FMP has a value but SEC baseline is missing for this metric/period.",
                    fmp_value=fmp_fact.value,
                )
            )
        elif fmp_fact is None and sec_fact is not None:
            notes.append(
                DiscrepancyNote(
                    code="fmp_missing",
                    message="SEC baseline present; no matching FMP row for cross-check.",
                    sec_value=sec_fact.value,
                )
            )
        return notes

    if sec_fact.value == 0:
        rel = 0.0 if fmp_fact.value == 0 else 1.0
    else:
        rel = abs(sec_fact.value - fmp_fact.value) / abs(sec_fact.value)

    if rel <= soft_tolerance:
        notes.append(
            DiscrepancyNote(
                code="aligned",
                message=f"SEC and FMP agree within {soft_tolerance:.0%}.",
                sec_value=sec_fact.value,
                fmp_value=fmp_fact.value,
                relative_diff=rel,
            )
        )
        return notes

    reasons: list[str] = []
    if sec_fact.evidence.concept and "Revenue" in (sec_fact.evidence.concept or ""):
        reasons.append("possible revenue definition / taxonomy mapping difference")
    if (sec_fact.period.end_date or None) != (fmp_fact.period.end_date or None):
        reasons.append("period end-date mismatch (fiscal calendar vs calendar mapping)")
    if sec_fact.frame and "YTD" in str(sec_fact.frame):
        reasons.append("SEC frame may be YTD / restated rather than pure annual")
    if not reasons:
        reasons.append(
            "possible restatement, mapping, unit scaling, or vendor normalization difference"
        )

    severity = "material" if rel > hard_tolerance else "minor"
    notes.append(
        DiscrepancyNote(
            code=f"sec_fmp_{severity}_gap",
            message=(
                f"SEC vs FMP relative difference {rel:.2%} ({severity}). "
                f"Likely causes: {'; '.join(reasons)}."
            ),
            sec_value=sec_fact.value,
            fmp_value=fmp_fact.value,
            relative_diff=rel,
        )
    )
    return notes
