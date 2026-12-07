from finverify.evidence.sec import SecCompanyFactsClient
from finverify.models import FiscalPeriod, MetricName


def test_match_prefers_period_end_matching_fiscal_year() -> None:
    """Comparative 10-K rows share fy; pick the end date for the requested year."""
    client = SecCompanyFactsClient.__new__(SecCompanyFactsClient)
    node = {
        "units": {
            "USD": [
                {
                    "fy": 2024,
                    "fp": "FY",
                    "end": "2022-09-24",
                    "val": 394_328_000_000,
                    "form": "10-K",
                    "frame": "CY2022",
                    "accn": "0000320193-24-000123",
                    "filed": "2024-11-01",
                },
                {
                    "fy": 2024,
                    "fp": "FY",
                    "end": "2023-09-30",
                    "val": 383_285_000_000,
                    "form": "10-K",
                    "frame": None,
                    "accn": "0000320193-24-000123",
                    "filed": "2024-11-01",
                },
                {
                    "fy": 2024,
                    "fp": "FY",
                    "end": "2024-09-28",
                    "val": 391_035_000_000,
                    "form": "10-K",
                    "frame": None,
                    "accn": "0000320193-24-000123",
                    "filed": "2024-11-01",
                },
            ]
        }
    }
    fact = client._match_observation(
        ticker="AAPL",
        cik="0000320193",
        metric=MetricName.REVENUE,
        period=FiscalPeriod(fiscal_year=2024, fiscal_period="FY"),
        concept="RevenueFromContractWithCustomerExcludingAssessedTax",
        taxonomy="us-gaap",
        node=node,
        prefer_annual=True,
    )
    assert fact is not None
    assert fact.value == 391_035_000_000
    assert str(fact.period.end_date) == "2024-09-28"
    assert fact.evidence.accession_number == "0000320193-24-000123"
