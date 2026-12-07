"""In-memory / sample SQLite FMP stub so the pipeline runs without a private DB."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from finverify.fmp.sqlite import SqliteFmpReader
from finverify.logging_config import get_logger

logger = get_logger("fmp.stub")

# Approximate public annual figures used for offline demos / CI.
# Values are illustrative samples aligned with commonly cited SEC totals;
# live SEC responses remain the authority during real verification.
SAMPLE_ROWS: list[dict[str, object]] = [
    # AAPL
    {
        "ticker": "AAPL",
        "fiscal_year": 2024,
        "fiscal_period": "FY",
        "date": "2024-09-28",
        "revenue": 391_035_000_000,
        "net_income": 93_736_000_000,
        "operating_income": 123_216_000_000,
        "eps_diluted": 6.08,
        "total_assets": 364_980_000_000,
        "total_liabilities": 308_030_000_000,
        "total_stockholders_equity": 56_950_000_000,
        "link": "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm",
    },
    {
        "ticker": "AAPL",
        "fiscal_year": 2023,
        "fiscal_period": "FY",
        "date": "2023-09-30",
        "revenue": 383_285_000_000,
        "net_income": 96_995_000_000,
        "operating_income": 114_301_000_000,
        "eps_diluted": 6.13,
        "total_assets": 352_583_000_000,
        "total_liabilities": 290_437_000_000,
        "total_stockholders_equity": 62_146_000_000,
        "link": "https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm",
    },
    {
        "ticker": "AAPL",
        "fiscal_year": 2022,
        "fiscal_period": "FY",
        "date": "2022-09-24",
        "revenue": 394_328_000_000,
        "net_income": 99_803_000_000,
        "operating_income": 119_437_000_000,
        "eps_diluted": 6.11,
        "total_assets": 352_755_000_000,
        "total_liabilities": 302_083_000_000,
        "total_stockholders_equity": 50_672_000_000,
        "link": "https://www.sec.gov/Archives/edgar/data/320193/000032019322000108/aapl-20220924.htm",
    },
    # MSFT
    {
        "ticker": "MSFT",
        "fiscal_year": 2024,
        "fiscal_period": "FY",
        "date": "2024-06-30",
        "revenue": 245_122_000_000,
        "net_income": 88_136_000_000,
        "operating_income": 109_433_000_000,
        "eps_diluted": 11.80,
        "total_assets": 512_163_000_000,
        "total_liabilities": 243_686_000_000,
        "total_stockholders_equity": 268_477_000_000,
        "link": "https://www.sec.gov/",
    },
    # TSLA
    {
        "ticker": "TSLA",
        "fiscal_year": 2023,
        "fiscal_period": "FY",
        "date": "2023-12-31",
        "revenue": 96_773_000_000,
        "net_income": 14_997_000_000,
        "operating_income": 8_891_000_000,
        "eps_diluted": 4.30,
        "total_assets": 106_618_000_000,
        "total_liabilities": 43_009_000_000,
        "total_stockholders_equity": 62_634_000_000,
        "link": "https://www.sec.gov/",
    },
]


class StubFmpReader(SqliteFmpReader):
    """SQLite-backed sample FMP dataset shipped for demos."""

    def __init__(self, db_path: Path | None = None) -> None:
        path = db_path or Path(__file__).resolve().parents[3] / "data" / "fmp_sample.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_sample_db(path)
        logger.info("Using FMP stub SQLite at %s", path)
        super().__init__(path)

    @staticmethod
    def _ensure_sample_db(path: Path) -> None:
        conn = sqlite3.connect(path)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS fmp_income_statement (
                    ticker TEXT NOT NULL,
                    fiscal_year INTEGER NOT NULL,
                    fiscal_period TEXT NOT NULL,
                    date TEXT,
                    revenue REAL,
                    net_income REAL,
                    operating_income REAL,
                    eps_diluted REAL,
                    filling_date TEXT,
                    accepted_date TEXT,
                    link TEXT,
                    final_link TEXT,
                    PRIMARY KEY (ticker, fiscal_year, fiscal_period)
                );
                CREATE TABLE IF NOT EXISTS fmp_balance_sheet (
                    ticker TEXT NOT NULL,
                    fiscal_year INTEGER NOT NULL,
                    fiscal_period TEXT NOT NULL,
                    date TEXT,
                    total_assets REAL,
                    total_liabilities REAL,
                    total_stockholders_equity REAL,
                    link TEXT,
                    final_link TEXT,
                    PRIMARY KEY (ticker, fiscal_year, fiscal_period)
                );
                """
            )
            for row in SAMPLE_ROWS:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO fmp_income_statement (
                        ticker, fiscal_year, fiscal_period, date,
                        revenue, net_income, operating_income, eps_diluted,
                        link, final_link
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["ticker"],
                        row["fiscal_year"],
                        row["fiscal_period"],
                        row["date"],
                        row["revenue"],
                        row["net_income"],
                        row["operating_income"],
                        row["eps_diluted"],
                        row["link"],
                        row["link"],
                    ),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO fmp_balance_sheet (
                        ticker, fiscal_year, fiscal_period, date,
                        total_assets, total_liabilities, total_stockholders_equity,
                        link, final_link
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["ticker"],
                        row["fiscal_year"],
                        row["fiscal_period"],
                        row["date"],
                        row["total_assets"],
                        row["total_liabilities"],
                        row["total_stockholders_equity"],
                        row["link"],
                        row["link"],
                    ),
                )
            conn.commit()
        finally:
            conn.close()


__all__ = ["SAMPLE_ROWS", "StubFmpReader"]
