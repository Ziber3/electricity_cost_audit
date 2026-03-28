const serviceStatus = document.querySelector("#service-status");
const serviceMeta = document.querySelector("#service-meta");
const actionFeedback = document.querySelector("#action-feedback");
const jsonPayload = document.querySelector("#json-payload");
const fileInput = document.querySelector("#file-input");
const sourceType = document.querySelector("#source-type");
const resultViewer = document.querySelector("#result-viewer");
const ruleBadges = document.querySelector("#rule-badges");

const summaryOverall = document.querySelector("#summary-overall");
const summaryRisk = document.querySelector("#summary-risk");
const summaryTask = document.querySelector("#summary-task");
const summaryAgents = document.querySelector("#summary-agents");

function makeTaskCode(prefix) {
  return `${prefix}_${Date.now()}_${Math.random().toString(16).slice(2, 8)}`;
}

function setFeedback(message, isError = false) {
  actionFeedback.textContent = message;
  actionFeedback.style.color = isError ? "#b42318" : "#665c51";
}

function renderRules(ruleResults = []) {
  ruleBadges.innerHTML = "";
  for (const item of ruleResults) {
    const badge = document.createElement("span");
    badge.className = `badge ${item.status}`;
    badge.textContent = `${item.rule_id}: ${item.status}`;
    ruleBadges.appendChild(badge);
  }
}

function renderSummary(payload) {
  const auditResult = payload.audit_result ?? payload;
  summaryOverall.textContent = auditResult.overall_result ?? "-";
  summaryRisk.textContent = auditResult.risk_level ?? "-";
  summaryTask.textContent = auditResult.audit_task_code ?? "-";
  summaryAgents.textContent = (auditResult.invoked_agents ?? []).join(", ") || "-";
  renderRules(auditResult.rule_check_results ?? []);
  resultViewer.textContent = JSON.stringify(payload, null, 2);
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Request failed: ${response.status}`);
  }
  return payload;
}

async function refreshHealth() {
  try {
    const payload = await requestJson("/health");
    serviceStatus.textContent = payload.status;
    serviceMeta.textContent = `${payload.service} · v${payload.version}`;
  } catch (error) {
    serviceStatus.textContent = "error";
    serviceMeta.textContent = String(error.message);
  }
}

async function initPolicies() {
  setFeedback("正在初始化演示政策...");
  try {
    const payload = await requestJson("/api/v1/demo/init-policies", {
      method: "POST",
    });
    setFeedback(`政策初始化完成：created=${payload.created}, existing=${payload.existing}`);
  } catch (error) {
    setFeedback(error.message, true);
  }
}

async function loadSample() {
  setFeedback("正在加载示例 JSON...");
  try {
    const payload = await requestJson("/api/v1/demo/standardized-bill");
    payload.audit_task_code = makeTaskCode("frontend_json");
    jsonPayload.value = JSON.stringify(payload, null, 2);
    setFeedback("示例账单 JSON 已加载。");
  } catch (error) {
    setFeedback(error.message, true);
  }
}

async function auditJson() {
  setFeedback("正在提交 JSON 审计...");
  try {
    const payload = JSON.parse(jsonPayload.value);
    payload.audit_task_code = makeTaskCode("frontend_json");
    const result = await requestJson("/api/v1/audit/standardized-bill", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    renderSummary(result);
    setFeedback("JSON 审计完成。");
  } catch (error) {
    setFeedback(error.message, true);
  }
}

async function auditFile() {
  const file = fileInput.files?.[0];
  if (!file) {
    setFeedback("请先选择文件。", true);
    return;
  }

  setFeedback("正在上传文件并执行审计...");
  const formData = new FormData();
  formData.append("source_type", sourceType.value);
  formData.append("task_code", makeTaskCode("frontend_file"));
  formData.append("file", file);

  try {
    const result = await requestJson("/api/v1/audit/from-file", {
      method: "POST",
      body: formData,
    });
    renderSummary(result);
    setFeedback("文件审计完成。");
  } catch (error) {
    setFeedback(error.message, true);
  }
}

document.querySelector("#init-policy-btn").addEventListener("click", initPolicies);
document.querySelector("#load-sample-btn").addEventListener("click", loadSample);
document.querySelector("#audit-json-btn").addEventListener("click", auditJson);
document.querySelector("#audit-file-btn").addEventListener("click", auditFile);

refreshHealth();
