# FinVerify Report — AAPL

**Claim:** Apple reported about $391 billion in revenue for FY2024
**Verdict:** `supported`
**Claim type:** `historical_financial_fact`
**Data quality:** `High`
**Generated (UTC):** 2026-12-07T07:39:27Z

## Summary

Claimed value $391.00B matches SEC $391.04B within 2% (Δ=0.01%).

## Parsed claim

- Metric: `revenue`
- Period: `FY2024`
- Claimed value (USD): `391,000,000,000.00`
- Parse confidence: `0.99`

## SEC evidence (baseline)

- Value: `391,035,000,000.00` USD
- Concept: `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`
- Form: `10-K`
- Accession: `0000320193-24-000123`
- Filing URL: https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.htm
- Filed: `2024-11-01`
- Period end: `2024-09-28`

## FMP cross-check

- Value: `391,035,000,000.00` USD
- Source ref: `sqlite:fmp_sample.db`
- Link: https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm

## Data quality

SEC baseline present; no material quality issues detected.

Checks run: sec_presence, accounting_identity, cross_period_jump, sec_fmp_spread

| Code | Severity | Message |
|---|---|---|
| `accounting_identity_ok` | info | Accounting identity holds within 2%. |


## Discrepancies

- `aligned` (Δ=0.00%): SEC and FMP agree within 1%.

## Disclaimer

FinVerify prefers SEC as the baseline and never treats a single source as infallible. When data quality is Low, the verdict is `data_source_doubtful` rather than a forced true/false call. This tool is for research assistance, not investment advice.
