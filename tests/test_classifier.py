from finverify.claim_parser import classify_and_parse
from finverify.models import ClaimType, MetricName


def test_classify_aapl_revenue_claim() -> None:
    result = classify_and_parse(
        "Apple reported about $391 billion in revenue for FY2024",
        ticker="AAPL",
    )
    assert result.claim_type == ClaimType.HISTORICAL_FINANCIAL_FACT
    assert result.metric == MetricName.REVENUE
    assert result.period is not None
    assert result.period.fiscal_year == 2024
    assert result.claimed_value_usd == 391_000_000_000


def test_forecast_not_historical() -> None:
    result = classify_and_parse("Analysts expect AAPL revenue will grow next year")
    assert result.claim_type == ClaimType.ANALYST_FORECAST
