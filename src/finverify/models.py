"""Shared domain models for FinVerify."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ClaimType(str, Enum):
    HISTORICAL_FINANCIAL_FACT = "historical_financial_fact"
    OPERATING_STATEMENT = "operating_statement"
    MARKET_SHARE = "market_share"
    ANALYST_FORECAST = "analyst_forecast"
    MEDIA_REPORT = "media_report"
    RUMOR = "rumor"
    UNKNOWN = "unknown"


class Verdict(str, Enum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    NOT_SUPPORTED = "not_supported"
    UNVERIFIABLE = "unverifiable"
    DATA_SOURCE_DOUBTFUL = "data_source_doubtful"


class DataQualityLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class MetricName(str, Enum):
    REVENUE = "revenue"
    NET_INCOME = "net_income"
    TOTAL_ASSETS = "total_assets"
    TOTAL_LIABILITIES = "total_liabilities"
    STOCKHOLDERS_EQUITY = "stockholders_equity"
    OPERATING_INCOME = "operating_income"
    EPS_DILUTED = "eps_diluted"
    UNKNOWN = "unknown"


class FiscalPeriod(BaseModel):
    """Fiscal period reference (annual or quarterly)."""

    fiscal_year: int
    fiscal_period: str = "FY"  # FY | Q1 | Q2 | Q3 | Q4
    end_date: date | None = None

    def label(self) -> str:
        if self.fiscal_period.upper() in {"FY", "YEAR", "ANNUAL"}:
            return f"FY{self.fiscal_year}"
        return f"{self.fiscal_period.upper()} {self.fiscal_year}"


class EvidenceSource(BaseModel):
    """Provenance for a fact observation."""

    source: str  # "sec" | "fmp"
    accession_number: str | None = None
    filing_url: str | None = None
    form: str | None = None
    filed_at: date | None = None
    concept: str | None = None
    taxonomy: str | None = None
    raw_ref: str | None = None


class FinancialFact(BaseModel):
    """A single metric observation from one data source."""

    ticker: str
    cik: str | None = None
    metric: MetricName
    value: float
    unit: str = "USD"
    period: FiscalPeriod
    evidence: EvidenceSource
    frame: str | None = None
    extras: dict[str, Any] = Field(default_factory=dict)


class ClaimParseResult(BaseModel):
    """Structured interpretation of a natural-language claim."""

    raw_claim: str
    claim_type: ClaimType
    ticker: str | None = None
    metric: MetricName = MetricName.UNKNOWN
    claimed_value: float | None = None
    claimed_unit: str | None = None  # USD, billion, million, etc.
    claimed_value_usd: float | None = None
    period: FiscalPeriod | None = None
    confidence: float = 0.0
    notes: list[str] = Field(default_factory=list)


class QualityIssue(BaseModel):
    code: str
    severity: str  # info | warning | error
    message: str


class DataQualityReport(BaseModel):
    level: DataQualityLevel
    issues: list[QualityIssue] = Field(default_factory=list)
    checks_run: list[str] = Field(default_factory=list)
    summary: str = ""


class DiscrepancyNote(BaseModel):
    code: str
    message: str
    sec_value: float | None = None
    fmp_value: float | None = None
    relative_diff: float | None = None


class VerificationResult(BaseModel):
    claim: str
    ticker: str
    claim_type: ClaimType
    verdict: Verdict
    parsed: ClaimParseResult
    sec_fact: FinancialFact | None = None
    fmp_fact: FinancialFact | None = None
    data_quality: DataQualityReport
    discrepancies: list[DiscrepancyNote] = Field(default_factory=list)
    explanation: str = ""
    generated_at: datetime = Field(default_factory=datetime.utcnow)
