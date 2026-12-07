"""SEC Company Facts client with accession / filing URL provenance."""

from __future__ import annotations

import json
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Self

import httpx

from finverify.config import Settings
from finverify.logging_config import get_logger
from finverify.models import EvidenceSource, FinancialFact, FiscalPeriod, MetricName

logger = get_logger("evidence.sec")

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
SEC_ARCHIVES_BASE = "https://www.sec.gov/Archives/edgar/data"

# Preferred US-GAAP / IFRS concepts per metric (ordered).
METRIC_CONCEPTS: dict[MetricName, list[str]] = {
    MetricName.REVENUE: [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "Revenues",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueGoodsNet",
    ],
    MetricName.NET_INCOME: [
        "NetIncomeLoss",
        "ProfitLoss",
        "NetIncomeLossAvailableToCommonStockholdersBasic",
    ],
    MetricName.TOTAL_ASSETS: ["Assets"],
    MetricName.TOTAL_LIABILITIES: ["Liabilities"],
    MetricName.STOCKHOLDERS_EQUITY: [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "Equity",
    ],
    MetricName.OPERATING_INCOME: [
        "OperatingIncomeLoss",
    ],
    MetricName.EPS_DILUTED: [
        "EarningsPerShareDiluted",
    ],
}


class SecError(RuntimeError):
    """Raised when SEC data cannot be fetched or parsed."""


class SecCompanyFactsClient:
    """Fetch and query SEC XBRL Company Facts with local JSON cache."""

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self._owns_client = client is None
        self._client = client or httpx.Client(
            timeout=60.0,
            headers={
                "User-Agent": self.settings.sec_user_agent,
                "Accept-Encoding": "gzip, deflate",
            },
            follow_redirects=True,
        )
        self.settings.cache_dir.mkdir(parents=True, exist_ok=True)
        self._ticker_map: dict[str, str] | None = None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def resolve_cik(self, ticker: str) -> str:
        mapping = self._load_ticker_map()
        cik = mapping.get(ticker.upper())
        if not cik:
            raise SecError(f"Ticker {ticker!r} not found in SEC company tickers map")
        return cik

    def fetch_company_facts(self, ticker: str) -> dict[str, Any]:
        cik = self.resolve_cik(ticker)
        cache_path = self.settings.cache_dir / f"companyfacts_CIK{cik}.json"
        if cache_path.exists():
            age_hours = (time.time() - cache_path.stat().st_mtime) / 3600
            if age_hours < 24:
                logger.debug("Using cached Company Facts for %s (CIK %s)", ticker, cik)
                return json.loads(cache_path.read_text(encoding="utf-8"))

        url = SEC_COMPANY_FACTS_URL.format(cik=cik)
        logger.info("Fetching SEC Company Facts for %s from %s", ticker.upper(), url)
        response = self._client.get(url)
        if response.status_code == 404:
            raise SecError(f"No Company Facts for ticker={ticker} CIK={cik}")
        response.raise_for_status()
        data = response.json()
        cache_path.write_text(json.dumps(data), encoding="utf-8")
        return data

    def get_fact(
        self,
        ticker: str,
        metric: MetricName,
        period: FiscalPeriod,
        *,
        prefer_annual: bool = True,
    ) -> FinancialFact | None:
        facts = self.fetch_company_facts(ticker)
        cik = str(facts.get("cik", self.resolve_cik(ticker))).zfill(10)
        concepts = METRIC_CONCEPTS.get(metric, [])
        us_gaap = facts.get("facts", {}).get("us-gaap", {})
        ifrs = facts.get("facts", {}).get("ifrs-full", {})

        for concept in concepts:
            for taxonomy, bag in (("us-gaap", us_gaap), ("ifrs-full", ifrs)):
                node = bag.get(concept)
                if not node:
                    continue
                hit = self._match_observation(
                    ticker=ticker.upper(),
                    cik=cik,
                    metric=metric,
                    period=period,
                    concept=concept,
                    taxonomy=taxonomy,
                    node=node,
                    prefer_annual=prefer_annual,
                )
                if hit is not None:
                    return hit
        logger.warning(
            "No SEC fact match for %s %s %s",
            ticker,
            metric.value,
            period.label(),
        )
        return None

    def list_recent_values(
        self,
        ticker: str,
        metric: MetricName,
        *,
        limit: int = 8,
        annual_only: bool = True,
    ) -> list[FinancialFact]:
        """Return recent observations for quality / trend checks."""
        facts = self.fetch_company_facts(ticker)
        cik = str(facts.get("cik", self.resolve_cik(ticker))).zfill(10)
        concepts = METRIC_CONCEPTS.get(metric, [])
        us_gaap = facts.get("facts", {}).get("us-gaap", {})
        collected: list[FinancialFact] = []

        for concept in concepts:
            node = us_gaap.get(concept)
            if not node:
                continue
            units = node.get("units", {})
            series = units.get("USD") or units.get("USD/shares") or next(iter(units.values()), [])
            for obs in series:
                if annual_only and obs.get("fp") not in {None, "FY"}:
                    # Keep annual frames; skip pure quarter points when annual_only.
                    form = (obs.get("form") or "").upper()
                    if form not in {"10-K", "10-K/A"} and obs.get("fp") not in {"FY"}:
                        continue
                period = FiscalPeriod(
                    fiscal_year=int(obs.get("fy") or 0),
                    fiscal_period=str(obs.get("fp") or "FY"),
                    end_date=_parse_date(obs.get("end")),
                )
                if period.fiscal_year <= 0:
                    continue
                collected.append(
                    self._to_fact(
                        ticker=ticker.upper(),
                        cik=cik,
                        metric=metric,
                        value=float(obs["val"]),
                        unit="USD" if "USD" in units else next(iter(units.keys()), "USD"),
                        period=period,
                        concept=concept,
                        taxonomy="us-gaap",
                        obs=obs,
                    )
                )
            if collected:
                break

        collected.sort(key=lambda f: (f.period.end_date or date.min, f.period.fiscal_year), reverse=True)
        return collected[:limit]

    def balance_sheet_snapshot(
        self,
        ticker: str,
        period: FiscalPeriod,
    ) -> dict[str, FinancialFact | None]:
        return {
            "assets": self.get_fact(ticker, MetricName.TOTAL_ASSETS, period),
            "liabilities": self.get_fact(ticker, MetricName.TOTAL_LIABILITIES, period),
            "equity": self.get_fact(ticker, MetricName.STOCKHOLDERS_EQUITY, period),
        }

    def _load_ticker_map(self) -> dict[str, str]:
        if self._ticker_map is not None:
            return self._ticker_map
        cache_path = self.settings.cache_dir / "company_tickers.json"
        data: dict[str, Any]
        if cache_path.exists() and (time.time() - cache_path.stat().st_mtime) < 24 * 3600:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            logger.info("Fetching SEC ticker map")
            response = self._client.get(SEC_TICKERS_URL)
            response.raise_for_status()
            data = response.json()
            cache_path.write_text(json.dumps(data), encoding="utf-8")

        mapping: dict[str, str] = {}
        for row in data.values():
            ticker = str(row.get("ticker", "")).upper()
            cik = str(row.get("cik_str", "")).zfill(10)
            if ticker and cik:
                mapping[ticker] = cik
        self._ticker_map = mapping
        return mapping

    def _match_observation(
        self,
        *,
        ticker: str,
        cik: str,
        metric: MetricName,
        period: FiscalPeriod,
        concept: str,
        taxonomy: str,
        node: dict[str, Any],
        prefer_annual: bool,
    ) -> FinancialFact | None:
        units = node.get("units", {})
        preferred_unit_keys = ["USD", "USD/shares"]
        series: list[dict[str, Any]] = []
        unit_used = "USD"
        for key in preferred_unit_keys:
            if key in units:
                series = units[key]
                unit_used = key
                break
        if not series and units:
            unit_used, series = next(iter(units.items()))

        target_fp = period.fiscal_period.upper()
        if target_fp in {"YEAR", "ANNUAL"}:
            target_fp = "FY"

        candidates: list[dict[str, Any]] = []
        for obs in series:
            if int(obs.get("fy") or 0) != period.fiscal_year:
                continue
            fp = str(obs.get("fp") or "").upper()
            if target_fp == "FY":
                if fp and fp != "FY":
                    continue
                if prefer_annual:
                    form = (obs.get("form") or "").upper()
                    # Prefer 10-K / annual frames; still allow explicit FY points.
                    if (
                        form
                        and form not in {"10-K", "10-K/A"}
                        and "CY" not in str(obs.get("frame") or "")
                        and fp != "FY"
                    ):
                        continue
            else:
                if fp != target_fp:
                    continue
            candidates.append(obs)

        if not candidates:
            # Fallback: match by calendar year end date when fy missing/mismatched
            for obs in series:
                end = _parse_date(obs.get("end"))
                if end and end.year == period.fiscal_year:
                    fp = str(obs.get("fp") or "").upper()
                    if target_fp == "FY" and (not fp or fp == "FY"):
                        candidates.append(obs)

        if not candidates:
            return None

        # 10-K filings embed comparative prior years under the same fy/fp.
        # Prefer the observation whose period end matches the requested fiscal year.
        def rank(obs: dict[str, Any]) -> tuple[int, int, int, int, str, str]:
            end = _parse_date(obs.get("end"))
            end_year_match = 1 if end and end.year == period.fiscal_year else 0
            frame = str(obs.get("frame") or "")
            expected_frame = f"CY{period.fiscal_year}"
            frame_match = 1 if (not frame or frame == expected_frame) else 0
            # Duration facts for income; instantaneous (*I) frames are weaker for flow metrics.
            duration_score = 0 if frame.endswith("I") else 1
            form = (obs.get("form") or "").upper()
            form_score = 2 if form in {"10-K", "10-K/A"} else 1 if form.startswith("10-Q") else 0
            end_key = end.isoformat() if end else ""
            filed = str(obs.get("filed") or "")
            return (end_year_match, frame_match, form_score, duration_score, end_key, filed)

        best = max(candidates, key=rank)
        return self._to_fact(
            ticker=ticker,
            cik=cik,
            metric=metric,
            value=float(best["val"]),
            unit=unit_used,
            period=FiscalPeriod(
                fiscal_year=period.fiscal_year,
                fiscal_period=target_fp,
                end_date=_parse_date(best.get("end")),
            ),
            concept=concept,
            taxonomy=taxonomy,
            obs=best,
        )

    def _to_fact(
        self,
        *,
        ticker: str,
        cik: str,
        metric: MetricName,
        value: float,
        unit: str,
        period: FiscalPeriod,
        concept: str,
        taxonomy: str,
        obs: dict[str, Any],
    ) -> FinancialFact:
        accession = _normalize_accession(obs.get("accn"))
        filing_url = None
        if accession:
            cik_int = str(int(cik))
            accession_nodash = accession.replace("-", "")
            filing_url = f"{SEC_ARCHIVES_BASE}/{cik_int}/{accession_nodash}/{accession}-index.htm"
        return FinancialFact(
            ticker=ticker,
            cik=cik,
            metric=metric,
            value=value,
            unit=unit,
            period=period,
            frame=obs.get("frame"),
            evidence=EvidenceSource(
                source="sec",
                accession_number=accession,
                filing_url=filing_url,
                form=obs.get("form"),
                filed_at=_parse_date(obs.get("filed")),
                concept=concept,
                taxonomy=taxonomy,
                raw_ref=f"{taxonomy}:{concept}",
            ),
            extras={"start": obs.get("start"), "end": obs.get("end")},
        )


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _normalize_accession(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip()
    if "-" in raw:
        return raw
    if len(raw) == 18 and raw.isdigit():
        return f"{raw[:10]}-{raw[10:12]}-{raw[12:]}"
    return raw


def load_cached_facts(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
