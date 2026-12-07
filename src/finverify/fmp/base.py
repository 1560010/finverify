"""Abstract interface for local FMP (Financial Modeling Prep) stores."""

from __future__ import annotations

from abc import ABC, abstractmethod

from finverify.models import FinancialFact, FiscalPeriod, MetricName

# Expected SQLite schema when pointing at a real local FMP store:
#
# CREATE TABLE fmp_income_statement (
#     ticker TEXT NOT NULL,
#     fiscal_year INTEGER NOT NULL,
#     fiscal_period TEXT NOT NULL,   -- 'FY' | 'Q1' | 'Q2' | 'Q3' | 'Q4'
#     date TEXT,                     -- period end date ISO
#     revenue REAL,
#     net_income REAL,
#     operating_income REAL,
#     eps_diluted REAL,
#     filling_date TEXT,
#     accepted_date TEXT,
#     link TEXT,
#     final_link TEXT,
#     PRIMARY KEY (ticker, fiscal_year, fiscal_period)
# );
#
# CREATE TABLE fmp_balance_sheet (
#     ticker TEXT NOT NULL,
#     fiscal_year INTEGER NOT NULL,
#     fiscal_period TEXT NOT NULL,
#     date TEXT,
#     total_assets REAL,
#     total_liabilities REAL,
#     total_stockholders_equity REAL,
#     link TEXT,
#     final_link TEXT,
#     PRIMARY KEY (ticker, fiscal_year, fiscal_period)
# );
#
# Point FinVerify at a real store with:
#   export FINVERIFY_FMP_SQLITE=/path/to/fmp.db
#   # or: finverify check "..." --ticker AAPL --fmp-sqlite /path/to/fmp.db


class FmpReader(ABC):
    """Read company financials from a local FMP-backed store."""

    @abstractmethod
    def get_fact(
        self,
        ticker: str,
        metric: MetricName,
        period: FiscalPeriod,
    ) -> FinancialFact | None:
        """Return one metric observation, or None if missing."""

    @abstractmethod
    def list_facts(
        self,
        ticker: str,
        metric: MetricName,
        *,
        limit: int = 8,
    ) -> list[FinancialFact]:
        """Return recent observations for the metric (newest first)."""

    def close(self) -> None:
        """Optional cleanup."""
