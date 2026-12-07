# FinVerify

US-equity **financial claim verification** engine.

Given a market claim (or AI-generated financial statement), FinVerify:

1. Classifies the claim (MVP focus: **historical financial facts**)
2. Fetches **SEC Company Facts** as the authority baseline (accession number + filing URL)
3. Cross-checks a **local FMP** store (bundled SQLite stub by default)
4. Scores **data quality** (`High` / `Medium` / `Low`)
5. Emits a Markdown report with verdict + evidence chain

When quality is **Low**, FinVerify marks `data_source_doubtful` instead of forcing a true/false verdict. No single source is treated as infallible.

## Requirements

- Python 3.11+
- [uv](https://github.com/astral-sh/uv)

## Install

```bash
uv sync
```

This installs the `finverify` console script into `.venv`.

## Web UI + API

Same verification pipeline as the CLI, with a bilingual (中文 / English) single-page UI.

```bash
uv run finverify serve
# open http://127.0.0.1:8000/
```

Equivalent:

```bash
uv run uvicorn finverify.api:app --host 127.0.0.1 --port 8000
```

- `GET /` — web UI (pre-filled AAPL FY2024 revenue demo claim)
- `POST /api/check` — JSON body `{ "claim": "...", "ticker": "AAPL" }`
- `GET /api/health` — liveness

Optional serve flags: `--host`, `--port / -p`, `--reload`, `-v`.

Demo claim (pre-filled in the UI): *Apple reported about $391 billion in revenue for FY2024* / ticker `AAPL`. After **核验 Run**, you should see verdict **支持 / supported**, SEC accession, FMP compare, and data quality. A sample screenshot lives at `examples/finverify-ui-aapl-fy2024.png`.

## CLI

```bash
uv run finverify check "Apple reported about $391 billion in revenue for FY2024" --ticker AAPL
```

Useful flags:

| Flag | Meaning |
|------|---------|
| `--ticker / -t` | Required US ticker |
| `--output / -o` | Write Markdown report to a file |
| `--fmp-sqlite PATH` | Point at your local FMP SQLite DB |
| `--use-stub / --no-stub` | Bundled sample FMP DB (default: stub on) |
| `--fiscal-year YYYY` | Supply period when the claim omits one |
| `--llm` | Optional litellm assist for parsing |
| `-v` | Debug logging |

Environment variables:

- `FINVERIFY_SEC_USER_AGENT` — SEC-compliant User-Agent (required by SEC fair-access policy)
- `FINVERIFY_CACHE_DIR` — Company Facts cache directory (default `~/.cache/finverify`)
- `FINVERIFY_FMP_SQLITE` — path to real FMP SQLite
- `FINVERIFY_FMP_STUB=0` — disable stub when you rely on a real DB only
- `FINVERIFY_LLM=1` / `FINVERIFY_LLM_MODEL` — enable optional LLM parsing

## Example claims

```bash
# AAPL revenue (FY2024)
uv run finverify check "Apple reported about \$391 billion in revenue for FY2024" --ticker AAPL -o examples/aapl-revenue.md

# AAPL net income
uv run finverify check "AAPL net income was about \$94 billion in FY2024" --ticker AAPL

# MSFT revenue
uv run finverify check "Microsoft posted roughly \$245 billion in revenue for FY2024" --ticker MSFT

# Unsupported magnitude (expects non-zero exit code 2)
uv run finverify check "Apple revenue was \$50 billion in FY2024" --ticker AAPL

# Forecast (unverifiable in MVP scope)
uv run finverify check "Analysts expect Apple revenue will reach \$450 billion next year" --ticker AAPL
```

## Local FMP store

FinVerify talks to FMP data through `FmpReader` (`src/finverify/fmp/base.py`).

Default: a **stub SQLite** sample at `data/fmp_sample.db` (created on first use) so the pipeline runs without a private DB.

### Expected schema

```sql
CREATE TABLE fmp_income_statement (
    ticker TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_period TEXT NOT NULL,   -- 'FY' | 'Q1' | 'Q2' | 'Q3' | 'Q4'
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

CREATE TABLE fmp_balance_sheet (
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
```

Point at a real store:

```bash
export FINVERIFY_FMP_SQLITE=/path/to/your/fmp.db
uv run finverify check "..." --ticker AAPL --no-stub
# or
uv run finverify check "..." --ticker AAPL --fmp-sqlite /path/to/your/fmp.db
```

## Package layout

```
src/finverify/
  claim_parser/    # rules (+ optional litellm)
  evidence/        # SEC Company Facts client
  fmp/             # FMP reader interface, SQLite adapter, stub
  data_quality/    # High/Medium/Low scoring
  discrepancy/     # SEC vs FMP gap notes
  verifier/        # historical-fact engine
  report/          # Markdown renderer
  static/          # Web UI (HTML/CSS/JS)
  api.py           # FastAPI app
  cli.py           # check + serve
```

## Development

```bash
uv sync
uv run pytest
uv run ruff check src tests
```

## Disclaimer

Research assistance only — not investment advice. Prefer primary SEC filings for decisions.
