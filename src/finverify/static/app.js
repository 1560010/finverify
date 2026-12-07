/* FinVerify web UI */

const VERDICT_ZH = {
  supported: "支持",
  partially_supported: "部分支持",
  not_supported: "不支持",
  unverifiable: "无法验证",
  data_source_doubtful: "数据源存疑",
};

const CLAIM_TYPE_ZH = {
  historical_financial_fact: "已发生财务事实",
  operating_statement: "经营声明",
  market_share: "市场份额",
  analyst_forecast: "分析师预测",
  media_report: "媒体报道",
  rumor: "传闻",
  unknown: "未知",
};

const form = document.getElementById("check-form");
const resultEl = document.getElementById("result");
const errorEl = document.getElementById("form-error");
const runBtn = document.getElementById("run-btn");

function fmtMoney(value, unit) {
  if (value == null || Number.isNaN(Number(value))) return "—";
  const n = Number(value);
  const abs = Math.abs(n);
  let text;
  if (abs >= 1e12) text = `$${(n / 1e12).toFixed(2)}T`;
  else if (abs >= 1e9) text = `$${(n / 1e9).toFixed(2)}B`;
  else if (abs >= 1e6) text = `$${(n / 1e6).toFixed(2)}M`;
  else text = `$${n.toLocaleString()}`;
  return unit && unit !== "USD" ? `${text} (${unit})` : text;
}

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function factBlock(title, fact, emptyMsg) {
  if (!fact) {
    return `<article class="section"><h3>${esc(title)}</h3><p class="meta">${esc(emptyMsg)}</p></article>`;
  }
  const ev = fact.evidence || {};
  const url = ev.filing_url
    ? `<a href="${esc(ev.filing_url)}" target="_blank" rel="noopener noreferrer">${esc(ev.filing_url)}</a>`
    : "—";
  const concept =
    ev.taxonomy && ev.concept ? `${ev.taxonomy}:${ev.concept}` : ev.concept || ev.raw_ref || "—";
  return `
    <article class="section">
      <h3>${esc(title)}</h3>
      <dl class="kv">
        <dt>数值 Value</dt><dd><strong>${esc(fmtMoney(fact.value, fact.unit))}</strong></dd>
        <dt>期间 Period</dt><dd>${esc(fact.period?.fiscal_period || "")} ${esc(fact.period?.fiscal_year || "")}${
          fact.period?.end_date ? ` · end ${esc(fact.period.end_date)}` : ""
        }</dd>
        <dt>概念 Concept</dt><dd><code>${esc(concept)}</code></dd>
        <dt>表格 Form</dt><dd>${esc(ev.form || "—")}</dd>
        <dt>登录号 Accession</dt><dd><code>${esc(ev.accession_number || "—")}</code></dd>
        <dt>链接 URL</dt><dd>${url}</dd>
      </dl>
    </article>`;
}

function renderResult(payload) {
  const r = payload.result;
  const verdict = r.verdict;
  const quality = r.data_quality?.level || "—";
  const claimType = r.claim_type;

  const issues = (r.data_quality?.issues || [])
    .map(
      (i) =>
        `<li><code>${esc(i.code)}</code> · ${esc(i.severity)} — ${esc(i.message)}</li>`
    )
    .join("");

  const discrepancies = (r.discrepancies || [])
    .map((d) => {
      const delta =
        d.relative_diff != null ? ` (Δ=${(Number(d.relative_diff) * 100).toFixed(2)}%)` : "";
      return `<li><code>${esc(d.code)}</code>${esc(delta)} — ${esc(d.message)}</li>`;
    })
    .join("");

  resultEl.hidden = false;
  resultEl.innerHTML = `
    <div class="summary">
      <div class="verdict-row">
        <span class="badge ${esc(verdict)}">结论 ${esc(VERDICT_ZH[verdict] || verdict)} · ${esc(verdict)}</span>
        <span class="badge quality-${esc(quality)}">数据质量 ${esc(quality)}</span>
        <span class="badge neutral">类型 ${esc(CLAIM_TYPE_ZH[claimType] || claimType)}</span>
        <span class="badge neutral">${esc(r.ticker)}</span>
      </div>
      <p class="explain">${esc(r.explanation || "")}</p>
      <p class="meta">主张：${esc(r.claim)}</p>
    </div>
    <div class="grid two">
      ${factBlock("SEC 证据（基准）", r.sec_fact, "未匹配到 SEC 事实。")}
      ${factBlock("FMP 交叉对照", r.fmp_fact, "未找到 FMP 记录（stub/DB miss）。")}
    </div>
    <article class="section">
      <h3>数据质量 Data quality</h3>
      <p class="explain">${esc(r.data_quality?.summary || "")}</p>
      ${
        issues
          ? `<ul class="list">${issues}</ul>`
          : `<p class="meta">无额外质量问题条目。</p>`
      }
    </article>
    <article class="section">
      <h3>差异说明 Discrepancies</h3>
      ${
        discrepancies
          ? `<ul class="list">${discrepancies}</ul>`
          : `<p class="meta">无差异备注。</p>`
      }
    </article>
  `;
  resultEl.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorEl.hidden = true;
  runBtn.disabled = true;
  runBtn.textContent = "核验中…";

  const fiscalRaw = document.getElementById("fiscal-year").value.trim();
  const body = {
    claim: document.getElementById("claim").value.trim(),
    ticker: document.getElementById("ticker").value.trim(),
    use_stub: true,
  };
  if (fiscalRaw) body.fiscal_year = Number(fiscalRaw);

  try {
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || res.statusText || "Request failed");
    }
    renderResult(data);
  } catch (err) {
    resultEl.hidden = true;
    errorEl.hidden = false;
    errorEl.textContent = err?.message || String(err);
  } finally {
    runBtn.disabled = false;
    runBtn.textContent = "核验 Run";
  }
});

fetch("/api/health")
  .then((r) => r.json())
  .then((h) => {
    const el = document.getElementById("ver");
    if (el && h.version) el.textContent = h.version;
  })
  .catch(() => {});
