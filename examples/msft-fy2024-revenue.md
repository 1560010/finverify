# FinVerify Report — MSFT

**Claim:** Microsoft posted roughly $245 billion in revenue for FY2024
**Verdict:** `supported`
**Claim type:** `historical_financial_fact`
**Data quality:** `High`
**Generated (UTC):** 2026-12-07T07:39:50Z

## Summary

Claimed value $245.00B matches SEC $245.12B within 2% (Δ=0.05%).

## Parsed claim

- Metric: `revenue`
- Period: `FY2024`
- Claimed value (USD): `245,000,000,000.00`
- Parse confidence: `0.99`

## SEC evidence (baseline)

- Value: `245,122,000,000.00` USD
- Concept: `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`
- Form: `10-K`
- Accession: `0000950170-24-087843`
- Filing URL: https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/0000950170-24-087843-index.htm
- Filed: `2024-07-30`
- Period end: `2024-06-30`

## FMP cross-check

- Value: `245,122,000,000.00` USD
- Source ref: `sqlite:fmp_sample.db`
- Link: https://www.sec.gov/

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
