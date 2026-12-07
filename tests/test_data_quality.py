from finverify.data_quality import score_data_quality
from finverify.models import (
    DataQualityLevel,
    EvidenceSource,
    FinancialFact,
    FiscalPeriod,
    MetricName,
)


def _fact(value: float, metric: MetricName = MetricName.REVENUE) -> FinancialFact:
    return FinancialFact(
        ticker="AAPL",
        metric=metric,
        value=value,
        period=FiscalPeriod(fiscal_year=2024, fiscal_period="FY"),
        evidence=EvidenceSource(source="sec", accession_number="0000320193-24-000123"),
    )


def test_high_quality_when_sec_present() -> None:
    report = score_data_quality(sec_fact=_fact(100.0))
    assert report.level == DataQualityLevel.HIGH


def test_low_when_sec_missing() -> None:
    report = score_data_quality(sec_fact=None)
    assert report.level == DataQualityLevel.LOW


def test_identity_break_is_low() -> None:
    report = score_data_quality(
        sec_fact=_fact(100.0),
        balance_sheet={
            "assets": _fact(100.0, MetricName.TOTAL_ASSETS),
            "liabilities": _fact(10.0, MetricName.TOTAL_LIABILITIES),
            "equity": _fact(10.0, MetricName.STOCKHOLDERS_EQUITY),
        },
    )
    assert report.level == DataQualityLevel.LOW
