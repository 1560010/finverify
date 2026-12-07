from datetime import datetime

from finverify.models import (
    ClaimParseResult,
    ClaimType,
    DataQualityLevel,
    DataQualityReport,
    MetricName,
    Verdict,
    VerificationResult,
)
from finverify.report import render_markdown_report


def test_report_contains_verdict() -> None:
    result = VerificationResult(
        claim="test",
        ticker="AAPL",
        claim_type=ClaimType.HISTORICAL_FINANCIAL_FACT,
        verdict=Verdict.SUPPORTED,
        parsed=ClaimParseResult(
            raw_claim="test",
            claim_type=ClaimType.HISTORICAL_FINANCIAL_FACT,
            metric=MetricName.REVENUE,
        ),
        data_quality=DataQualityReport(level=DataQualityLevel.HIGH, summary="ok"),
        explanation="ok",
        generated_at=datetime(2024, 1, 1),
    )
    md = render_markdown_report(result)
    assert "**Verdict:** `supported`" in md
    assert "SEC evidence" in md
