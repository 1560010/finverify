"""Markdown report renderer for verification results."""

from __future__ import annotations

from finverify.models import VerificationResult


def render_markdown_report(result: VerificationResult) -> str:
    lines: list[str] = [
        f"# FinVerify Report — {result.ticker}",
        "",
        f"**Claim:** {result.claim}",
        f"**Verdict:** `{result.verdict.value}`",
        f"**Claim type:** `{result.claim_type.value}`",
        f"**Data quality:** `{result.data_quality.level.value}`",
        f"**Generated (UTC):** {result.generated_at.isoformat(timespec='seconds')}Z",
        "",
        "## Summary",
        "",
        result.explanation or "_No explanation._",
        "",
        "## Parsed claim",
        "",
        f"- Metric: `{result.parsed.metric.value}`",
        f"- Period: `{result.parsed.period.label() if result.parsed.period else 'n/a'}`",
        f"- Claimed value (USD): `{_num(result.parsed.claimed_value_usd)}`",
        f"- Parse confidence: `{result.parsed.confidence:.2f}`",
    ]
    if result.parsed.notes:
        lines.append("- Notes:")
        for note in result.parsed.notes:
            lines.append(f"  - {note}")

    lines.extend(["", "## SEC evidence (baseline)", ""])
    if result.sec_fact:
        ev = result.sec_fact.evidence
        lines.extend(
            [
                f"- Value: `{_num(result.sec_fact.value)}` {result.sec_fact.unit}",
                f"- Concept: `{ev.taxonomy}:{ev.concept}`",
                f"- Form: `{ev.form or 'n/a'}`",
                f"- Accession: `{ev.accession_number or 'n/a'}`",
                f"- Filing URL: {ev.filing_url or '_n/a_'}",
                f"- Filed: `{ev.filed_at or 'n/a'}`",
                f"- Period end: `{result.sec_fact.period.end_date or 'n/a'}`",
            ]
        )
    else:
        lines.append("_No SEC fact matched._")

    lines.extend(["", "## FMP cross-check", ""])
    if result.fmp_fact:
        ev = result.fmp_fact.evidence
        lines.extend(
            [
                f"- Value: `{_num(result.fmp_fact.value)}` {result.fmp_fact.unit}",
                f"- Source ref: `{ev.raw_ref or 'fmp'}`",
                f"- Link: {ev.filing_url or '_n/a_'}",
            ]
        )
    else:
        lines.append("_No FMP row found (stub/DB miss)._")

    lines.extend(["", "## Data quality", "", result.data_quality.summary, ""])
    if result.data_quality.checks_run:
        lines.append(f"Checks run: {', '.join(result.data_quality.checks_run)}")
        lines.append("")
    if result.data_quality.issues:
        lines.append("| Code | Severity | Message |")
        lines.append("|---|---|---|")
        for issue in result.data_quality.issues:
            msg = issue.message.replace("|", "\\|")
            lines.append(f"| `{issue.code}` | {issue.severity} | {msg} |")
        lines.append("")

    lines.extend(["", "## Discrepancies", ""])
    if result.discrepancies:
        for note in result.discrepancies:
            delta = (
                f" (Δ={note.relative_diff:.2%})" if note.relative_diff is not None else ""
            )
            lines.append(f"- `{note.code}`{delta}: {note.message}")
    else:
        lines.append("_None._")

    lines.extend(
        [
            "",
            "## Disclaimer",
            "",
            (
                "FinVerify prefers SEC as the baseline and never treats a single source as "
                "infallible. When data quality is Low, the verdict is `data_source_doubtful` "
                "rather than a forced true/false call. This tool is for research assistance, "
                "not investment advice."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _num(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.2f}"
