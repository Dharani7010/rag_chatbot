const $ = (id) => document.getElementById(id);
const state = { llmReady: false, chunks: 0, busy: false, metricsOn: true, lastAnswer: "", recents: [] };
let coverageTimer = null;
let coverageSeq = 0;

function loadRecents() {
  try {
    const raw = localStorage.getItem("rag_recent_questions");
    return raw ? JSON.parse(raw) : [];
  } catch (e) {
    return [];
  }
}

function saveRecents() {
  try {
    localStorage.setItem("rag_recent_questions", JSON.stringify(state.recents));
  } catch (e) {}
}

async function api(path, options) {
  options = options || {};
  const opts = { method: options.method || "GET", headers: {} };
  const key = localStorage.getItem("rag_api_key");
  if (key) opts.headers["X-API-Key"] = key;
  if (options.body instanceof FormData) {
    opts.body = options.body;
  } else if (options.body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(options.body);
  }
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch (e) {}
  if (!res.ok) {
    let detail = data && data.detail !== undefined ? data.detail : data;
    if (detail && typeof detail !== "string") detail = JSON.stringify(detail);
    const err = new Error(detail || res.statusText || ("HTTP " + res.status));
    err.status = res.status;
    if (res.status === 401) err.message = "Add your RAG_API_KEY in settings";
    throw err;
  }
  return data;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function formatAnswer(text) {
  return escapeHtml(text)
    .replace(/\[(\d+)\]/g, '<span class="cite">[$1]</span>')
    .replace(/\n/g, "<br>");
}

let toastTimer = null;
function showToast(message, isError) {
  const el = $("toast");
  el.textContent = message;
  el.className = "toast" + (isError ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 4500);
}

function hideToast() {
  clearTimeout(toastTimer);
  $("toast").classList.add("hidden");
}

async function refreshHealth() {
  try {
    const health = await api("/health");
    const stats = health.stats || {};
    state.chunks = stats.total_chunks || 0;
    state.llmReady = stats.llm_configured === true;
    $("chunkText").textContent = state.chunks + (state.chunks === 1 ? " chunk indexed" : " chunks indexed");
    $("statusDot").className = "dot ok";
    $("statusText").textContent = "Local retrieval ready - " + state.chunks + " chunks";
    if (state.llmReady) {
      $("userStatus").textContent = "Gemini ready";
      if (state.chunks > 0) {
        $("heroSub").textContent = "Your knowledge base has " + state.chunks + " indexed chunks. What do you want to know?";
      } else {
        $("heroSub").textContent = "Load the sample FAQ or upload a file, then ask a question.";
      }
    } else {
      $("userStatus").textContent = "LLM not configured";
      $("heroSub").textContent = "Add GEMINI_API_KEY to .env and restart the server to enable answers.";
    }
    if (!state.busy) $("btnAsk").disabled = !state.llmReady;
  } catch (err) {
    $("statusDot").className = "dot bad";
    $("statusText").textContent = "Server offline";
  }
}

async function ingestSample() {
  $("btnSample").disabled = true;
  showToast("Loading sample FAQ...", false);
  try {
    const res = await api("/documents/ingest-sample", { method: "POST" });
    showToast("Loaded " + res.source_documents + " documents into " + res.chunks_indexed + " chunks.", false);
    await refreshHealth();
  } catch (err) {
    showToast(err.message, true);
  } finally {
    $("btnSample").disabled = false;
  }
}

async function uploadFile(event) {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  showToast("Uploading " + file.name + "...", false);
  try {
    const res = await api("/documents/upload", { method: "POST", body: form });
    showToast("Indexed " + res.chunks_indexed + " chunks from " + file.name + ".", false);
    await refreshHealth();
  } catch (err) {
    showToast(err.message, true);
  } finally {
    event.target.value = "";
  }
}

function renderRecents() {
  const list = $("recentList");
  const filter = $("threadSearch").value.trim().toLowerCase();
  list.innerHTML = "";
  const items = state.recents.filter((item) => item.q.toLowerCase().includes(filter));
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "recent-empty";
    empty.textContent = filter ? "No matching questions." : "Your asked questions will appear here.";
    list.appendChild(empty);
    return;
  }
  items.forEach((item) => {
    const btn = document.createElement("button");
    btn.className = "recent-item";
    btn.type = "button";
    btn.innerHTML = '<svg class="icon"><use href="#i-clock"></use></svg><span></span>';
    btn.querySelector("span").textContent = item.q;
    btn.addEventListener("click", () => {
      $("question").value = item.q;
      autoGrow();
      askQuestion();
    });
    list.appendChild(btn);
  });
}

function rememberQuestion(question) {
  const rest = state.recents.filter((item) => item.q !== question);
  state.recents = [{ q: question, ts: Date.now() }].concat(rest).slice(0, 8);
  saveRecents();
  renderRecents();
}

function shortSource(path) {
  if (!path) return "unknown source";
  const parts = String(path).replaceAll(String.fromCharCode(92), "/").split("/");
  return parts[parts.length - 1];
}

function renderSources(sources) {
  const list = $("sourcesList");
  list.innerHTML = "";
  if (!sources || !sources.length) {
    $("sourcesCount").textContent = "0 found";
    return;
  }
  $("sourcesCount").textContent = sources.length + " passages";
  sources.forEach((source) => {
    const item = document.createElement("div");
    item.className = "source";
    const icon = document.createElement("span");
    icon.className = "source-icon";
    icon.innerHTML = '<svg class="icon"><use href="#i-file"></use></svg>';
    const body = document.createElement("div");
    body.className = "source-body";
    const title = document.createElement("div");
    title.className = "source-title";
    const name = document.createElement("span");
    name.textContent = shortSource(source.source);
    const score = document.createElement("span");
    score.className = "source-score";
    score.textContent = "score " + Number(source.score).toFixed(2);
    title.append(name, score);
    const text = document.createElement("div");
    text.className = "source-text";
    text.textContent = source.preview || "";
    body.append(title, text);
    item.append(icon, body);
    list.appendChild(item);
  });
}

function renderMetrics(metrics) {
  const box = $("metricsBox");
  box.innerHTML = "";
  const entries = metrics ? Object.entries(metrics) : [];
  if (!entries.length) {
    box.classList.add("hidden");
    return;
  }
  entries.forEach(([key, value]) => {
    const label = key === "faithfulness_proxy" ? "Faithfulness" : key === "answer_relevance_proxy" ? "Answer relevance" : key;
    const pct = Math.max(0, Math.min(100, Math.round(Number(value) * 100)));
    const item = document.createElement("div");
    item.className = "metric";
    const top = document.createElement("div");
    top.className = "metric-top";
    const name = document.createElement("span");
    name.textContent = label;
    const num = document.createElement("span");
    num.textContent = pct + "%";
    top.append(name, num);
    const bar = document.createElement("div");
    bar.className = "metric-bar";
    const fill = document.createElement("i");
    fill.style.width = pct + "%";
    bar.appendChild(fill);
    item.append(top, bar);
    box.appendChild(item);
  });
  box.classList.remove("hidden");
}

function setBusy(busy) {
  state.busy = busy;
  $("btnAsk").disabled = busy || !state.llmReady;
}

function renderMatchedTerms(terms) {
  const el = $("matchedTerms");
  if (!terms || !terms.length) {
    el.textContent = "";
    el.classList.add("hidden");
    return;
  }
  el.textContent = "Matched in your files: " + terms.join(", ");
  el.classList.remove("hidden");
}

async function askQuestion() {
  const question = $("question").value.trim();
  if (!question || state.busy) {
    if (!question) $("question").focus();
    return;
  }
  if (!state.llmReady) {
    showToast("LLM not configured. Add GEMINI_API_KEY to .env and restart.", true);
    return;
  }
  setBusy(true);
  showToast("Searching your documents and asking Gemini...", false);
  const panel = $("answerPanel");
  panel.classList.remove("hidden");
  $("answerQuestion").textContent = question;
  $("answerText").classList.remove("not-found");
  $("answerText").innerHTML = '<span class="muted">Thinking...</span>';
  renderMatchedTerms([]);
  $("metricsBox").classList.add("hidden");
  $("sourcesHead").classList.remove("hidden");
  $("sourcesList").classList.remove("hidden");
  $("sourcesList").innerHTML = "";
  $("sourcesCount").textContent = "";
  $("suggestions").classList.add("hidden");
  try {
    const result = await api("/query/ask", { method: "POST", body: { question: question, evaluate: state.metricsOn } });
    const hasRelated = result.has_related_content !== false;
    state.lastAnswer = result.answer || "";
    $("answerText").classList.toggle("not-found", !hasRelated);
    $("answerText").innerHTML = formatAnswer(result.answer || "");
    renderMatchedTerms(hasRelated ? (result.matched_terms || []) : []);
    renderMetrics(hasRelated ? (result.generation_metrics || null) : null);
    renderSources(hasRelated ? (result.sources || []) : []);
    $("sourcesHead").classList.toggle("hidden", !hasRelated);
    $("sourcesList").classList.toggle("hidden", !hasRelated);
    rememberQuestion(question);
    panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    hideToast();
  } catch (err) {
    state.lastAnswer = "";
    $("answerText").classList.remove("not-found");
    $("answerText").innerHTML = '<span class="muted">' + escapeHtml(err.message) + "</span>";
    renderMatchedTerms([]);
    renderMetrics(null);
    renderSources([]);
    $("sourcesHead").classList.add("hidden");
    $("sourcesList").classList.add("hidden");
    showToast(err.message, true);
  } finally {
    setBusy(false);
  }
}

function autoGrow() {
  const el = $("question");
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 180) + "px";
}

function resetThread() {
  $("question").value = "";
  autoGrow();
  $("answerPanel").classList.add("hidden");
  $("suggestions").classList.remove("hidden");
  $("sourcesList").innerHTML = "";
  $("answerText").innerHTML = "";
  $("answerText").classList.remove("not-found");
  renderMatchedTerms([]);
  $("sourcesHead").classList.remove("hidden");
  $("sourcesList").classList.remove("hidden");
  coverageSeq++;
  updateCoverageHint(null);
  hideToast();
  $("question").focus();
}

$("btnSample").addEventListener("click", ingestSample);
$("btnUpload").addEventListener("click", () => $("fileInput").click());
$("btnAttach").addEventListener("click", () => $("fileInput").click());
$("fileInput").addEventListener("change", uploadFile);
$("btnAsk").addEventListener("click", askQuestion);
$("question").addEventListener("input", autoGrow);
$("question").addEventListener("input", scheduleCoverageCheck);
$("question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    askQuestion();
  }
});
$("btnNew").addEventListener("click", resetThread);

$("btnMetrics").addEventListener("click", () => {
  state.metricsOn = !state.metricsOn;
  $("btnMetrics").classList.toggle("active", state.metricsOn);
});

$("btnCopy").addEventListener("click", async () => {
  if (!state.lastAnswer) return;
  try {
    await navigator.clipboard.writeText(state.lastAnswer);
    showToast("Answer copied.", false);
  } catch (err) {
    showToast("Copy failed.", true);
  }
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    $("question").value = button.dataset.q || "";
    autoGrow();
    askQuestion();
  });
});

$("navKnowledge").addEventListener("click", openKnowledgeBase);
$("kbClose").addEventListener("click", () => $("kbModal").classList.add("hidden"));
$("kbModal").addEventListener("click", (event) => {
  if (event.target === $("kbModal")) $("kbModal").classList.add("hidden");
});
$("navSources").addEventListener("click", () => {
  if ($("answerPanel").classList.contains("hidden")) {
    showToast("Ask a question to see its sources.", false);
  } else {
    $("sourcesList").scrollIntoView({ behavior: "smooth", block: "center" });
  }
});
$("threadSearch").addEventListener("input", renderRecents);
$("btnSettings").addEventListener("click", () => {
  state.recents = [];
  saveRecents();
  renderRecents();
  showToast("Recent questions cleared.", false);
});

document.addEventListener("keydown", (event) => {
  if (!(event.ctrlKey || event.metaKey)) return;
  const key = event.key.toLowerCase();
  if (key === "k") {
    event.preventDefault();
    $("threadSearch").focus();
  } else if (key === "n") {
    event.preventDefault();
    resetThread();
  }
});

state.recents = loadRecents();
renderRecents();
refreshHealth();
setInterval(refreshHealth, 5000);

async function openKnowledgeBase() {
  $("kbModal").classList.remove("hidden");
  $("kbSummary").textContent = "Loading indexed documents...";
  $("kbList").innerHTML = "";
  try {
    const data = await api("/documents");
    renderKbDocuments(data);
  } catch (err) {
    $("kbSummary").textContent = "Could not load documents";
    const box = document.createElement("div");
    box.className = "kb-empty";
    box.textContent = err.message;
    $("kbList").appendChild(box);
  }
}

function renderKbDocuments(data) {
  const list = $("kbList");
  list.innerHTML = "";
  const docs = (data && data.documents) || [];
  const totalChunks = (data && data.total_chunks) || 0;
  $("kbSummary").textContent = docs.length + (docs.length === 1 ? " indexed document" : " indexed documents") + " - " + totalChunks + " chunks";
  if (!docs.length) {
    const empty = document.createElement("div");
    empty.className = "kb-empty";
    empty.textContent = "No documents indexed yet. Use Load sample FAQ or Upload to add documents.";
    list.appendChild(empty);
    return;
  }
  docs.forEach((doc) => {
    const item = document.createElement("div");
    item.className = "kb-item";
    const icon = document.createElement("span");
    icon.className = "source-icon";
    icon.innerHTML = '<svg class="icon"><use href="#i-file"></use></svg>';
    const body = document.createElement("div");
    body.className = "kb-body";
    const title = document.createElement("div");
    title.className = "kb-title";
    const name = document.createElement("span");
    name.textContent = doc.source;
    const tag = document.createElement("span");
    tag.className = "kb-tag";
    tag.textContent = doc.chunks + (doc.chunks === 1 ? " chunk" : " chunks");
    title.append(name, tag);
    if (doc.source_type) {
      const typeTag = document.createElement("span");
      typeTag.className = "kb-tag";
      typeTag.textContent = doc.source_type;
      title.appendChild(typeTag);
    }
    const preview = document.createElement("div");
    preview.className = "kb-preview";
    preview.textContent = doc.preview || "";
    const del = document.createElement("button");
    del.className = "kb-delete";
    del.textContent = "Delete";
    del.addEventListener("click", () => deleteDocument(doc.source));
    body.append(title, preview);
    item.append(icon, body, del);
    list.appendChild(item);
  });
}

async function deleteDocument(source) {
  try {
    const res = await api("/documents?source=" + encodeURIComponent(source), { method: "DELETE" });
    showToast("Deleted " + res.chunks_deleted + " chunks from " + source + ".", false);
    await refreshHealth();
    await openKnowledgeBase();
  } catch (err) {
    showToast(err.message, true);
  }
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") $("kbModal").classList.add("hidden");
});

function updateCoverageHint(result) {
  const el = $("coverageHint");
  if (!result) {
    el.textContent = "";
    el.className = "coverage-hint";
    return;
  }
  if (result.has_related_content) {
    const terms = (result.matched_terms || []).slice(0, 4).join(", ");
    el.textContent = "✓ covered by your files" + (terms ? ": " + terms : "");
    el.className = "coverage-hint ok";
  } else {
    el.textContent = "✗ no matching words in your files";
    el.className = "coverage-hint no";
  }
}

function scheduleCoverageCheck() {
  clearTimeout(coverageTimer);
  const text = $("question").value.trim();
  if (text.length < 3) {
    coverageSeq++;
    updateCoverageHint(null);
    return;
  }
  coverageTimer = setTimeout(async () => {
    const seq = ++coverageSeq;
    try {
      const res = await api("/query/check", { method: "POST", body: { question: text } });
      if (seq === coverageSeq) updateCoverageHint(res);
    } catch (err) {
      if (seq === coverageSeq) updateCoverageHint(null);
    }
  }, 400);
}
