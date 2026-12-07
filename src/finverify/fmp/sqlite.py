"""SQLite adapter for a local FMP-shaped financials database."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

from finverify.fmp.base import FmpReader
from finverify.logging_config import get_logger
from finverify.models import EvidenceSource, FinancialFact, FiscalPeriod, MetricName

logger = get_logger("fmp.sqlite")

INCOME_METRICS: dict[MetricName, str] = {
    MetricName.REVENUE: "revenue",
    MetricName.NET_INCOME: "net_income",
    MetricName.OPERATING_INCOME: "operating_income",
    MetricName.EPS_DILUTED: "eps_diluted",
}

BALANCE_METRICS: dict[MetricName, str] = {
    MetricName.TOTAL_ASSETS: "total_assets",
    MetricName.TOTAL_LIABILITIES: "total_liabilities",
    MetricName.STOCKHOLDERS_EQUITY: "total_stockholders_equity",
}


class SqliteFmpReader(FmpReader):
    """Read FMP-like tables from a local SQLite file."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"FMP SQLite database not found: {self.db_path}")
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        logger.debug("Opened FMP SQLite at %s", self.db_path)

    def close(self) -> None:
        self._conn.close()

    def get_fact(
        self,
        ticker: str,
        metric: MetricName,
        period: FiscalPeriod,
    ) -> FinancialFact | None:
        fp = period.fiscal_period.upper()
        if fp in {"YEAR", "ANNUAL"}:
            fp = "FY"
        ticker_u = ticker.upper()

        if metric in INCOME_METRICS:
            column = INCOME_METRICS[metric]
            row = self._conn.execute(
                f"""
                SELECT ticker, fiscal_year, fiscal_period, date, {column} AS value,
                       link, final_link
                FROM fmp_income_statement
                WHERE ticker = ? AND fiscal_year = ? AND fiscal_period = ?
                """,
                (ticker_u, period.fiscal_year, fp),
            ).fetchone()
        elif metric in BALANCE_METRICS:
            column = BALANCE_METRICS[metric]
            row = self._conn.execute(
                f"""
                SELECT ticker, fiscal_year, fiscal_period, date, {column} AS value,
                       link, final_link
                FROM fmp_balance_sheet
                WHERE ticker = ? AND fiscal_year = ? AND fiscal_period = ?
                """,
                (ticker_u, period.fiscal_year, fp),
            ).fetchone()
        else:
            return None

        if row is None or row["value"] is None:
            return None
        return self._row_to_fact(row, metric)

    def list_facts(
        self,
        ticker: str,
        metric: MetricName,
        *,
        limit: int = 8,
    ) -> list[FinancialFact]:
        ticker_u = ticker.upper()
        if metric in INCOME_METRICS:
            column = INCOME_METRICS[metric]
            rows = self._conn.execute(
                f"""
                SELECT ticker, fiscal_year, fiscal_period, date, {column} AS value,
                       link, final_link
                FROM fmp_income_statement
                WHERE ticker = ? AND {column} IS NOT NULL
                ORDER BY fiscal_year DESC, fiscal_period DESC
                LIMIT ?
                """,
                (ticker_u, limit),
            ).fetchall()
        elif metric in BALANCE_METRICS:
            column = BALANCE_METRICS[metric]
            rows = self._conn.execute(
                f"""
                SELECT ticker, fiscal_year, fiscal_period, date, {column} AS value,
                       link, final_link
                FROM fmp_balance_sheet
                WHERE ticker = ? AND {column} IS NOT NULL
                ORDER BY fiscal_year DESC, fiscal_period DESC
                LIMIT ?
                """,
                (ticker_u, limit),
            ).fetchall()
        else:
            return []
        return [self._row_to_fact(row, metric) for row in rows]

    def _row_to_fact(self, row: sqlite3.Row, metric: MetricName) -> FinancialFact:
        end = _parse_date(row["date"])
        link = row["final_link"] or row["link"]
        return FinancialFact(
            ticker=str(row["ticker"]).upper(),
            metric=metric,
            value=float(row["value"]),
            unit="USD" if metric != MetricName.EPS_DILUTED else "USD/shares",
            period=FiscalPeriod(
                fiscal_year=int(row["fiscal_year"]),
                fiscal_period=str(row["fiscal_period"]),
                end_date=end,
            ),
            evidence=EvidenceSource(
                source="fmp",
                filing_url=link,
                raw_ref=f"sqlite:{self.db_path.name}",
            ),
        )


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None
