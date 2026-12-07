# Example reports

Checked-in samples (re-run to refresh against live SEC):

| File | Scenario |
|------|----------|
| `aapl-fy2024-revenue.md` | Supported AAPL revenue claim |
| `aapl-fy2024-net-income.md` | Supported AAPL net income claim |
| `msft-fy2024-revenue.md` | Supported MSFT revenue claim |
| `aapl-fy2024-revenue-unsupported.md` | Not supported (wrong magnitude) |
| `aapl-forecast-unverifiable.md` | Forecast outside MVP scope |
| `finverify-ui-aapl-fy2024.png` | Web UI screenshot (AAPL FY2024 revenue) |

```bash
uv run finverify check "Apple reported about \$391 billion in revenue for FY2024" \
  --ticker AAPL -o examples/aapl-fy2024-revenue.md

# Web UI
uv run finverify serve
# open http://127.0.0.1:8000/
```
