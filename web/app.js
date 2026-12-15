const state = {
  conversationId: `session-${Date.now()}`,
  currentResult: null,
  busy: false,
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatNumber(value) {
  if (value === null || value === undefined || value === "") return "--";
  if (typeof value !== "number") return String(value);
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 }).format(value);
}

function formatMoney(value) {
  if (value === null || value === undefined) return "--";
  const number = Number(value);
  if (!Number.isFinite(number)) return "--";
  if (Math.abs(number) >= 100000000) return `¥${(number / 100000000).toFixed(2)}亿`;
  if (Math.abs(number) >= 10000) return `¥${(number / 10000).toFixed(2)}万`;
  return `¥${new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 }).format(number)}`;
}

function formatCell(key, value) {
  if (value === null || value === undefined) return "--";
  if (typeof value !== "number") return escapeHtml(value);
  if (key.includes("销售额") || key.includes("毛利额") || key.includes("贡献") || key.includes("客单价") || key.includes("均价")) {
    return formatMoney(value);
  }
  if (key.includes("%") || key.includes("率") || key.includes("pp")) {
    return `${formatNumber(value)}${key.includes("%") || key.includes("率") ? "%" : ""}`;
  }
  return formatNumber(value);
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`请求失败 (${response.status})`);
  return response.json();
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.remove("show"), 2400);
}

async function loadOverview() {
  try {
    const data = await fetchJson("/api/overview");
    const { kpis, period } = data;
    $("#kpi-revenue").textContent = formatMoney(kpis.revenue);
    $("#kpi-margin").textContent = `${formatNumber(kpis.gross_margin)}%`;
    $("#kpi-customers").textContent = formatNumber(kpis.active_customers);
    $("#kpi-risk").textContent = `${kpis.risk_skus} 个`;
    const growth = kpis.revenue_growth;
    const growthEl = $("#kpi-growth");
    if (growth === null || growth === undefined) {
      growthEl.textContent = `${period.label} · 环比缺少基准`;
    } else {
      growthEl.textContent = `${period.label} 环比 ${growth >= 0 ? "+" : ""}${formatNumber(growth)}%`;
      growthEl.className = growth >= 0 ? "positive" : "negative";
    }
  } catch (error) {
    showToast("经营概览加载失败");
  }
}

async function loadExamples() {
  try {
    const examples = await fetchJson("/api/examples");
    const tags = ["排名", "下滑", "库存", "复购", "趋势"];
    $("#quick-prompts").innerHTML = examples
      .filter((item) => tags.includes(item.tag))
      .map((item) => `<button class="quick-chip" type="button" data-question="${escapeHtml(item.question)}">${escapeHtml(item.tag)} · ${escapeHtml(item.question.slice(0, 18))}${item.question.length > 18 ? "…" : ""}</button>`)
      .join("");
    $$("[data-question]").forEach((button) => {
      button.addEventListener("click", () => sendQuestion(button.dataset.question));
    });
  } catch (error) {
    showToast("示例问题加载失败");
  }
}

function scrollMessages() {
  const list = $("#message-list");
  list.scrollTop = list.scrollHeight;
}

function addUserMessage(text) {
  const article = document.createElement("article");
  article.className = "message user-message";
  article.innerHTML = `<div class="message-body"><p>${escapeHtml(text)}</p></div>`;
  $("#message-list").appendChild(article);
  scrollMessages();
}

function addAssistantMessage(result) {
  const article = document.createElement("article");
  article.className = "message assistant-message";
  const labels = { ok: "已执行", clarify: "待澄清", refused: "已拦截", empty: "无记录", error: "执行失败" };
  const blocked = ["refused", "error"].includes(result.status) ? "blocked" : "";
  article.innerHTML = `
    <span class="avatar">析</span>
    <div class="message-body">
      <div class="message-meta">企析智能体 <span>${escapeHtml(result.latency_ms ?? 0)} ms</span></div>
      <p>${escapeHtml(result.answer)}</p>
      <div class="message-status">
        <span class="${blocked}">${escapeHtml(labels[result.status] || result.status)}</span>
        <span>${escapeHtml(result.plan?.time_label || "未指定期间")}</span>
        <span>${result.rows?.length || 0} 行结果</span>
      </div>
    </div>`;
  $("#message-list").appendChild(article);
  scrollMessages();
}

function addTypingMessage() {
  const article = document.createElement("article");
  article.className = "message assistant-message";
  article.id = "typing-message";
  article.innerHTML = `
    <span class="avatar">析</span>
    <div class="message-body">
      <div class="message-meta">企析智能体 <span>分析中</span></div>
      <div class="typing-dots"><i></i><i></i><i></i></div>
    </div>`;
  $("#message-list").appendChild(article);
  scrollMessages();
}

async function sendQuestion(question) {
  const clean = String(question || "").trim();
  if (!clean || state.busy) return;
  state.busy = true;
  $("#send-button").disabled = true;
  $("#conversation-state").innerHTML = '<i class="status-dot"></i>分析中';
  addUserMessage(clean);
  $("#question-input").value = "";
  addTypingMessage();
  try {
    const result = await fetchJson("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: clean, conversation_id: state.conversationId }),
    });
    $("#typing-message")?.remove();
    addAssistantMessage(result);
    renderResult(result);
  } catch (error) {
    $("#typing-message")?.remove();
    addAssistantMessage({ status: "error", answer: "服务暂时不可用，请确认本地智能体已经启动。", latency_ms: 0, rows: [], plan: {} });
  } finally {
    state.busy = false;
    $("#send-button").disabled = false;
    $("#conversation-state").innerHTML = '<i class="status-dot"></i>就绪';
  }
}

function renderResult(result) {
  state.currentResult = result;
  $("#result-meta").textContent = result.status === "ok"
    ? `${result.request_id} · ${result.latency_ms} ms · 置信度 ${Math.round((result.validation?.confidence || 0) * 100)}%`
    : result.status === "clarify"
      ? "等待补充条件"
      : result.status === "refused"
        ? "安全拦截，未执行SQL"
        : result.status === "empty"
          ? "筛选期间无记录"
          : "执行未完成";
  renderChart(result.chart || {});
  renderTable(result);
}

function renderChart(chart) {
  $("#chart-title").textContent = chart.title || "等待查询结果";
  $("#chart-unit").textContent = chart.unit ? `单位：${chart.unit}` : "";
  const body = $("#chart-body");
  if (!chart.labels?.length || chart.type === "table") {
    body.innerHTML = `<div class="empty-state">${chart.type === "table" ? "概览指标已整理在明细表中" : "本次结果暂无图表"}</div>`;
    return;
  }
  if (chart.type === "line") {
    body.innerHTML = renderLineChart(chart);
  } else if (chart.type === "comparison") {
    body.innerHTML = renderComparisonChart(chart);
  } else {
    body.innerHTML = renderBarChart(chart);
  }
}

function renderBarChart(chart) {
  const values = chart.series?.[0]?.values || [];
  const labels = chart.labels || [];
  const finite = values.map(Number).filter(Number.isFinite);
  const maxAbs = Math.max(...finite.map(Math.abs), 1);
  const hasNegative = finite.some((value) => value < 0);
  return `<div class="horizontal-bars">${labels.map((label, index) => {
    const value = Number(values[index] || 0);
    const width = Math.max(2, Math.abs(value) / maxAbs * 100);
    const tone = value < 0 ? "negative" : (hasNegative || chart.unit === "%" ? "amber" : "");
    return `<div class="bar-item" title="${escapeHtml(label)}: ${formatNumber(value)}">
      <span class="bar-label">${escapeHtml(label)}</span>
      <div class="bar-track"><div class="bar-fill ${tone}" style="width:${width}%"></div></div>
      <span class="bar-value">${formatNumber(value)}${chart.unit === "%" || chart.unit === "pp" ? chart.unit : ""}</span>
    </div>`;
  }).join("")}</div>`;
}

function renderComparisonChart(chart) {
  const values = chart.series?.[0]?.values || [];
  const labels = chart.labels || [];
  const max = Math.max(...values.map(Number), 1);
  return `<div class="comparison-chart">${labels.map((label, index) => {
    const value = Number(values[index] || 0);
    const height = Math.max(8, value / max * 170);
    return `<div class="comparison-column">
      <span class="comparison-value">${formatMoney(value)}</span>
      <div class="comparison-bar" style="height:${height}px"></div>
      <span class="comparison-label">${escapeHtml(label)}</span>
    </div>`;
  }).join("")}</div>`;
}

function renderLineChart(chart) {
  const labels = chart.labels || [];
  const series = chart.series || [];
  const width = 720;
  const height = 250;
  const left = 52;
  const right = 48;
  const top = 20;
  const bottom = 34;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const colors = ["#236451", "#b47a28"];
  const paths = series.map((item, seriesIndex) => {
    const values = item.values.map(Number);
    const min = Math.min(...values, 0);
    const max = Math.max(...values, 1);
    const range = max - min || 1;
    const points = values.map((value, index) => [
      left + (labels.length === 1 ? plotWidth / 2 : index / (labels.length - 1) * plotWidth),
      top + (1 - (value - min) / range) * plotHeight,
    ]);
    const path = points.map((point, index) => `${index === 0 ? "M" : "L"}${point[0].toFixed(1)},${point[1].toFixed(1)}`).join(" ");
    const dots = points.map(([x, y], index) => `<circle cx="${x}" cy="${y}" r="3" fill="${colors[seriesIndex]}"><title>${escapeHtml(labels[index])}: ${formatNumber(values[index])}</title></circle>`).join("");
    return `<path d="${path}" fill="none" stroke="${colors[seriesIndex]}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>${dots}`;
  }).join("");
  const xLabels = labels.map((label, index) => {
    if (labels.length > 8 && index % 2 !== 0 && index !== labels.length - 1) return "";
    const x = left + (labels.length === 1 ? plotWidth / 2 : index / (labels.length - 1) * plotWidth);
    return `<text x="${x}" y="${height - 10}" text-anchor="middle">${escapeHtml(label)}</text>`;
  }).join("");
  const grid = [0, 0.25, 0.5, 0.75, 1].map((ratio) => {
    const y = top + ratio * plotHeight;
    return `<line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}" stroke="#e5eae6" stroke-width="1"/>`;
  }).join("");
  return `
    <div class="line-legend">${series.map((item, index) => `<span><i class="legend-dot" style="background:${colors[index]}"></i>${escapeHtml(item.name)}</span>`).join("")}</div>
    <svg class="line-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(chart.title)}">${grid}${paths}${xLabels}</svg>`;
}

function renderTable(result) {
  const rows = result.rows || [];
  const columns = result.columns || [];
  $("#table-count").textContent = `${rows.length} 行`;
  if (!rows.length || !columns.length) {
    $("#table-body").innerHTML = '<div class="empty-state">暂无明细</div>';
    return;
  }
  const head = columns.map((column) => `<th>${escapeHtml(column)}</th>`).join("");
  const body = rows.map((row) => `<tr>${columns.map((column) => `<td>${formatCell(column, row[column])}</td>`).join("")}</tr>`).join("");
  $("#table-body").innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function bindEvents() {
  $("#send-button").addEventListener("click", () => sendQuestion($("#question-input").value));
  $("#question-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendQuestion($("#question-input").value);
    }
  });
  $("#focus-input").addEventListener("click", () => $("#question-input").focus());
}

async function init() {
  bindEvents();
  await Promise.all([loadOverview(), loadExamples()]);
  sendQuestion("2026年Q2各区域销售额与毛利率");
}

document.addEventListener("DOMContentLoaded", init);

