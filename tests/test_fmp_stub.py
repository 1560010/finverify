from finverify.fmp import StubFmpReader
from finverify.models import FiscalPeriod, MetricName


def test_stub_has_aapl_revenue() -> None:
    reader = StubFmpReader()
    try:
        fact = reader.get_fact(
            "AAPL",
            MetricName.REVENUE,
            FiscalPeriod(fiscal_year=2024, fiscal_period="FY"),
        )
        assert fact is not None
        assert fact.value == 391_035_000_000
    finally:
        reader.close()
