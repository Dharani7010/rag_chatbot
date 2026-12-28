const $ = (id) => document.getElementById(id);
const STORAGE = {
  conversation: "rag_current_conversation",
  metrics: "rag_metrics_on",
  hybrid: "rag_hybrid_on",
  rerank: "rag_rerank_on",
  expand: "rag_expand_on",
  topK: "rag_top_k",
  temperature: "rag_temperature",
  apiKey: "rag_api_key",
};

const state = {
  llmReady: false,
  chunks: 0,
  busy: false,
  metricsOn: localStorage.getItem(STORAGE.metrics) !== "0",
  hybridOn: localStorage.getItem(STORAGE.hybrid) !== "0",
  rerankOn: localStorage.getItem(STORAGE.rerank) !== "0",
  expandOn: localStorage.getItem(STORAGE.expand) !== "0",
  topK: Number(localStorage.getItem(STORAGE.topK) || 5),
  temperature: Number(localStorage.getItem(STORAGE.temperature) || 0.2),
  conversationId: null,
  messages: [],
  conversations: [],
  typing: false,
};

/* ---------------- API helper ---------------- */

async function api(path, options) {
  options = options || {};
  const opts = { method: options.method || "GET", headers: {} };
  const key = localStorage.getItem(STORAGE.apiKey);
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

/* ---------------- Formatting helpers ---------------- */

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function formatInline(raw) {
  // `raw` is already HTML-escaped. Protect inline code spans from other rules.
  const parts = String(raw).split(/(`[^`]+`)/g);
  return parts.map((part) => {
    if (part.length >= 2 && part.startsWith("`") && part.endsWith("`")) {
      return "<code>" + part.slice(1, -1) + "</code>";
    }
    return part
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\[(\d+)\]/g, '<button type="button" class="cite" data-cite="$1" title="View source $1">[$1]</button>');
  }).join("");
}

function formatAnswer(text) {
  const escaped = escapeHtml(String(text || ""));
  const codeBlocks = [];
  let work = escaped.replace(/```(?:\w+)?\n?([\s\S]*?)```/g, (match, code) => {
    codeBlocks.push(code.replace(/\n$/, ""));
    return "\u0000CODE" + (codeBlocks.length - 1) + "\u0000";
  });

  const html = [];
  let listTag = null;
  const closeList = () => {
    if (listTag) { html.push("</" + listTag + ">"); listTag = null; }
  };

  work.split("\n").forEach((rawLine) => {
    const line = rawLine.replace(/\s+$/, "");
    const trimmed = line.trim();
    if (!trimmed) { closeList(); return; }

    const codeMatch = trimmed.match(/^\u0000CODE(\d+)\u0000$/);
    if (codeMatch) {
      closeList();
      html.push("<pre><code>" + codeBlocks[Number(codeMatch[1])] + "</code></pre>");
      return;
    }
    if (/^[-*]\s+/.test(trimmed)) {
      if (listTag !== "ul") { closeList(); html.push("<ul>"); listTag = "ul"; }
      html.push("<li>" + formatInline(trimmed.replace(/^[-*]\s+/, "")) + "</li>");
      return;
    }
    if (/^\d+[.)]\s+/.test(trimmed)) {
      if (listTag !== "ol") { closeList(); html.push("<ol>"); listTag = "ol"; }
      html.push("<li>" + formatInline(trimmed.replace(/^\d+[.)]\s+/, "")) + "</li>");
      return;
    }
    const heading = trimmed.match(/^#{1,4}\s+(.*)$/);
    if (heading) {
      closeList();
      html.push('<p class="md-heading">' + formatInline(heading[1]) + "</p>");
      return;
    }
    closeList();
    html.push("<p>" + formatInline(line) + "</p>");
  });
  closeList();
  return html.join("");
}

function shortSource(path) {
  if (!path) return "unknown source";
  const parts = String(path).replaceAll(String.fromCharCode(92), "/").split("/");
  return parts[parts.length - 1];
}

function timeAgo(epochSeconds) {
  const ts = Number(epochSeconds || 0);
  const seconds = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return minutes + "m ago";
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return hours + "h ago";
  const days = Math.floor(hours / 24);
  if (days < 7) return days + "d ago";
  return new Date(ts * 1000).toLocaleDateString();
}

function formatClock(epochSeconds) {
  if (!epochSeconds) return "";
  return new Date(Number(epochSeconds) * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function newId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") return window.crypto.randomUUID();
  return "chat-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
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

function syncRetrievalPills() {
  [
    ["btnHybrid", state.hybridOn],
    ["btnRerank", state.rerankOn],
    ["btnExpand", state.expandOn],
  ].forEach(([id, enabled]) => $(id).classList.toggle("active", Boolean(enabled)));
}

function togglePill(buttonId, stateKey, storageKey) {
  state[stateKey] = !state[stateKey];
  localStorage.setItem(storageKey, state[stateKey] ? "1" : "0");
  $(buttonId).classList.toggle("active", state[stateKey]);
  syncSettingsControls();
}

function syncSettingsControls() {
  const topK = $("settingsTopK");
  const topKValue = $("settingsTopKValue");
  const temperature = $("settingsTemperature");
  const temperatureValue = $("settingsTemperatureValue");
  if (!topK || !temperature) return;
  topK.value = String(state.topK);
  topKValue.value = String(state.topK);
  topKValue.textContent = String(state.topK);
  temperature.value = String(state.temperature);
  temperatureValue.value = Number(state.temperature).toFixed(2);
  temperatureValue.textContent = Number(state.temperature).toFixed(2);
  $("settingsHybrid").checked = state.hybridOn;
  $("settingsRerank").checked = state.rerankOn;
  $("settingsExpand").checked = state.expandOn;
  $("settingsApiKey").value = localStorage.getItem(STORAGE.apiKey) || "";
}

async function copyToClipboard(text, okMessage) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(okMessage || "Copied.", false);
  } catch (err) {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      showToast(okMessage || "Copied.", false);
    } catch (e2) {
      showToast("Copy failed.", true);
    }
  }
}

/* ---------------- Health / documents ---------------- */

function updateSendButton() {
  $("btnAsk").disabled = state.busy || !state.llmReady || !$("question").value.trim();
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
        $("heroSub").textContent = "Your knowledge base has " + state.chunks + " indexed chunks. Ask a question and the model will answer from them.";
      } else {
        $("heroSub").textContent = "Load the sample FAQ or upload a file, then start chatting.";
      }
    } else {
      $("userStatus").textContent = "LLM not configured";
      $("heroSub").textContent = "Add GEMINI_API_KEY to .env and restart the server to enable answers.";
    }
  } catch (err) {
    $("statusDot").className = "dot bad";
    $("statusText").textContent = "Server offline";
  }
  updateSendButton();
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

/* ---------------- Chat history (sidebar) ---------------- */

async function refreshConversations() {
  const data = await api("/conversations");
  state.conversations = (data && data.conversations) || [];
  renderHistory();
}

function renderHistoryError(message) {
  const list = $("historyList");
  list.innerHTML = "";
  const empty = document.createElement("div");
  empty.className = "recent-empty";
  empty.textContent = message || "Could not load chat history.";
  list.appendChild(empty);
}

function renderHistory() {
  const list = $("historyList");
  const filter = ($("threadSearch").value || "").trim().toLowerCase();
  list.innerHTML = "";
  const items = state.conversations.filter((conv) => !filter || String(conv.title || "").toLowerCase().includes(filter));
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "recent-empty";
    empty.textContent = filter ? "No chats match your search." : "No chats yet. Start a conversation and it will show up here.";
    list.appendChild(empty);
    return;
  }
  items.forEach((conv) => {
    const item = document.createElement("div");
    item.className = "history-item" + (conv.id === state.conversationId ? " active" : "");

    const open = document.createElement("button");
    open.type = "button";
    open.className = "history-open";
    open.title = conv.title || "Untitled chat";
    open.innerHTML = '<svg class="icon"><use href="#i-chat"></use></svg><span class="history-text"><span class="history-title"></span><span class="history-meta"></span></span>';
    open.querySelector(".history-title").textContent = conv.title || "Untitled chat";
    const count = Number(conv.message_count || 0);
    open.querySelector(".history-meta").textContent = timeAgo(conv.updated_at) + " \u00b7 " + count + (count === 1 ? " message" : " messages");
    open.addEventListener("click", () => openConversation(conv.id));

    const del = document.createElement("button");
    del.type = "button";
    del.className = "history-delete";
    del.title = "Delete chat";
    del.setAttribute("aria-label", "Delete chat");
    del.innerHTML = '<svg class="icon"><use href="#i-trash"></use></svg>';
    del.addEventListener("click", (event) => {
      event.stopPropagation();
      deleteConversation(conv.id);
    });

    item.append(open, del);
    list.appendChild(item);
  });
}

async function openConversation(id) {
  if (state.busy) {
    showToast("Wait for the current reply to finish first.", true);
    return;
  }
  if (id === state.conversationId && state.messages.length) {
    $("question").focus();
    return;
  }
  try {
    const data = await api("/conversations/" + encodeURIComponent(id));
    state.conversationId = data.id;
    state.messages = data.messages || [];
    state.typing = false;
    localStorage.setItem(STORAGE.conversation, data.id);
    renderMessages();
    renderHistory();
    hideToast();
  } catch (err) {
    if (err.status === 404) {
      localStorage.removeItem(STORAGE.conversation);
      startNewChat();
      await refreshConversations().catch(() => {});
    } else {
      showToast(err.message, true);
    }
  }
}

function startNewChat() {
  if (state.busy) {
    showToast("Wait for the current reply to finish first.", true);
    return;
  }
  state.conversationId = null;
  state.messages = [];
  state.typing = false;
  localStorage.removeItem(STORAGE.conversation);
  $("question").value = "";
  autoGrow();
  updateSendButton();
  renderMessages();
  renderHistory();
  hideToast();
  $("question").focus();
}

async function deleteConversation(id) {
  const conv = state.conversations.find((c) => c.id === id);
  const label = conv && conv.title ? conv.title : "this chat";
  if (!window.confirm('Delete "' + label + '" from chat history?')) return;
  try {
    await api("/conversations/" + encodeURIComponent(id), { method: "DELETE" });
    if (state.conversationId === id) {
      state.conversationId = null;
      state.messages = [];
      state.typing = false;
      localStorage.removeItem(STORAGE.conversation);
      $("question").value = "";
      autoGrow();
      renderMessages();
    }
    await refreshConversations();
    updateSendButton();
    showToast("Chat deleted.", false);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function clearAllHistory() {
  if (!state.conversations.length) {
    showToast("No chat history to delete.", false);
    return;
  }
  if (!window.confirm("Delete all chat history? This cannot be undone.")) return;
  try {
    const res = await api("/conversations", { method: "DELETE" });
    state.conversationId = null;
    state.messages = [];
    state.typing = false;
    localStorage.removeItem(STORAGE.conversation);
    $("question").value = "";
    autoGrow();
    renderMessages();
    await refreshConversations();
    updateSendButton();
    const deleted = Number(res.deleted || 0);
    showToast("Deleted " + deleted + (deleted === 1 ? " chat." : " chats."), false);
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ---------------- Settings ---------------- */

function openSettings() {
  $("settingsModal").classList.remove("hidden");
  syncSettingsControls();
  api("/config").then((config) => {
    const provider = config.generation && config.generation.provider;
    const providerConfig = provider && config.generation ? config.generation[provider] : null;
    const configuredTemperature = providerConfig && Number(providerConfig.temperature);
    if (Number.isFinite(configuredTemperature)) {
      state.temperature = configuredTemperature;
      localStorage.setItem(STORAGE.temperature, String(configuredTemperature));
      syncSettingsControls();
    }
  }).catch((err) => {
    if (err.status !== 401) showToast("Could not load settings.", true);
  });
}

function closeSettings() {
  $("settingsModal").classList.add("hidden");
}

function resetSettings() {
  state.metricsOn = true;
  state.hybridOn = true;
  state.rerankOn = true;
  state.expandOn = true;
  state.topK = 5;
  state.temperature = 0.2;
  [STORAGE.metrics, STORAGE.hybrid, STORAGE.rerank, STORAGE.expand, STORAGE.topK, STORAGE.temperature].forEach((key) => localStorage.removeItem(key));
  $("btnMetrics").classList.add("active");
  syncRetrievalPills();
  syncSettingsControls();
  showToast("Settings reset to defaults.", false);
}

async function updateTemperature() {
  state.temperature = Number($("settingsTemperature").value);
  localStorage.setItem(STORAGE.temperature, String(state.temperature));
  try {
    await api("/config", { method: "PATCH", body: { generation_temperature: state.temperature } });
    showToast("Temperature updated.", false);
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ---------------- Message rendering ---------------- */

function scrollToBottom(smooth) {
  const scroller = $("chatScroll");
  requestAnimationFrame(() => {
    scroller.scrollTo({ top: scroller.scrollHeight, behavior: smooth === false ? "auto" : "smooth" });
  });
}

function buildMetricsElement(metrics) {
  const box = document.createElement("div");
  box.className = "msg-metrics";
  Object.entries(metrics || {}).forEach(([key, value]) => {
    const label = key === "faithfulness_proxy" ? "Faithfulness" : key === "answer_relevance_proxy" ? "Answer relevance" : key.replace(/_/g, " ");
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
  return box;
}

function buildSourcesElement(sources) {
  const wrap = document.createElement("div");
  wrap.className = "sources";
  sources.forEach((source, i) => {
    const index = source.index != null ? source.index : i + 1;
    const item = document.createElement("div");
    item.className = "source";
    item.dataset.sourceIndex = String(index);

    const icon = document.createElement("span");
    icon.className = "source-icon";
    icon.innerHTML = '<svg class="icon"><use href="#i-file"></use></svg>';

    const body = document.createElement("div");
    body.className = "source-body";

    const title = document.createElement("div");
    title.className = "source-title";
    const idx = document.createElement("span");
    idx.className = "source-index";
    idx.textContent = "[" + index + "]";
    const name = document.createElement("span");
    name.textContent = shortSource(source.source);
    const score = document.createElement("span");
    score.className = "source-score";
    score.textContent = "score " + Number(source.score || 0).toFixed(2);
    title.append(idx, name, score);

    const text = document.createElement("div");
    text.className = "source-text";
    text.textContent = source.preview || source.text || "";

    body.append(title, text);
    item.append(icon, body);
    wrap.appendChild(item);
  });
  return wrap;
}

function buildMessageElement(msg, index) {
  const row = document.createElement("div");
  row.className = "msg " + (msg.role === "user" ? "user" : "assistant") + (msg.error ? " error" : "");
  row.dataset.index = String(index);

  if (msg.role === "user") {
    const bubble = document.createElement("div");
    bubble.className = "user-bubble";
    bubble.textContent = msg.content || "";
    row.appendChild(bubble);
    return row;
  }

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.innerHTML = '<svg class="icon"><use href="#i-spark"></use></svg>';

  const body = document.createElement("div");
  body.className = "msg-body";

  const bubble = document.createElement("div");
  bubble.className = "assistant-bubble";

  const answer = document.createElement("div");
  answer.className = "answer-text";
  answer.innerHTML = formatAnswer(msg.content || "");
  bubble.appendChild(answer);

  if (msg.generation_metrics && Object.keys(msg.generation_metrics).length) {
    bubble.appendChild(buildMetricsElement(msg.generation_metrics));
  }

  const actions = document.createElement("div");
  actions.className = "msg-actions";
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "copy-btn";
  copy.dataset.action = "copy";
  copy.innerHTML = '<svg class="icon"><use href="#i-copy"></use></svg>Copy';
  actions.appendChild(copy);
  if (msg.created_at) {
    const time = document.createElement("span");
    time.className = "msg-time";
    time.textContent = formatClock(msg.created_at);
    actions.appendChild(time);
  }
  bubble.appendChild(actions);

  const sources = Array.isArray(msg.sources) ? msg.sources : [];
  if (sources.length) {
    const details = document.createElement("details");
    details.className = "msg-sources";
    const summary = document.createElement("summary");
    summary.innerHTML = '<svg class="icon"><use href="#i-layers"></use></svg><span>Sources (' + sources.length + ')</span><svg class="icon chev"><use href="#i-chevron"></use></svg>';
    details.appendChild(summary);
    details.appendChild(buildSourcesElement(sources));
    bubble.appendChild(details);
  }

  body.appendChild(bubble);
  row.append(avatar, body);
  return row;
}

function renderMessages(smooth) {
  const box = $("messages");
  box.innerHTML = "";
  const hasContent = state.messages.length > 0 || state.typing;
  $("emptyState").classList.toggle("hidden", hasContent);

  state.messages.forEach((msg, index) => {
    box.appendChild(buildMessageElement(msg, index));
  });

  if (state.typing) {
    const typing = document.createElement("div");
    typing.className = "msg assistant";
    typing.innerHTML = '<div class="msg-avatar"><svg class="icon"><use href="#i-spark"></use></svg></div>' +
      '<div class="msg-body"><div class="assistant-bubble"><span class="typing" aria-label="Assistant is typing"><i></i><i></i><i></i></span></div></div>';
    box.appendChild(typing);
  }
  scrollToBottom(smooth);
}

function setBusy(busy) {
  state.busy = busy;
  updateSendButton();
}

/* ---------------- Ask / chat ---------------- */

async function sendMessage() {
  const input = $("question");
  const question = input.value.trim();
  if (!question || state.busy) {
    if (!question) input.focus();
    return;
  }
  if (!state.llmReady) {
    showToast("LLM not configured. Add GEMINI_API_KEY to .env and restart the server.", true);
    return;
  }
  if (!state.conversationId) state.conversationId = newId();
  const convId = state.conversationId;

  input.value = "";
  autoGrow();
  hideToast();
  state.messages.push({ role: "user", content: question, created_at: Date.now() / 1000 });
  state.typing = true;
  setBusy(true);
  renderMessages();

  try {
    const result = await api("/query/ask", {
      method: "POST",
      body: {
        question: question,
        session_id: convId,
        top_k: state.topK,
        evaluate: state.metricsOn,
        use_hybrid: state.hybridOn,
        use_reranker: state.rerankOn,
        use_query_expansion: state.expandOn,
      },
    });
    const returnedId = result.session_id || convId;
    if (result.retrieval) {
      state.hybridOn = result.retrieval.hybrid !== false;
      state.rerankOn = result.retrieval.reranked !== false;
      state.expandOn = result.retrieval.query_expansion !== false;
      [
        ["btnHybrid", state.hybridOn],
        ["btnRerank", state.rerankOn],
        ["btnExpand", state.expandOn],
      ].forEach(([id, enabled]) => $(id).classList.toggle("active", enabled));
    }
    if (returnedId !== convId && state.conversationId === convId) {
      state.conversationId = returnedId;
    }
    state.typing = false;
    if (state.conversationId === returnedId) {
      state.messages.push({
        role: "assistant",
        content: result.answer || "",
        sources: result.sources || [],
        generation_metrics: result.generation_metrics || null,
        created_at: Date.now() / 1000,
      });
      localStorage.setItem(STORAGE.conversation, state.conversationId);
      renderMessages();
    }
    await refreshConversations().catch(() => {});
  } catch (err) {
    state.typing = false;
    if (state.conversationId === convId) {
      state.messages.push({
        role: "assistant",
        content: "Sorry \u2014 I couldn't generate a reply. " + (err.message || "Please try again."),
        error: true,
        created_at: Date.now() / 1000,
      });
      renderMessages();
    }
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

/* ---------------- Knowledge base modal ---------------- */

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
  if (!window.confirm('Delete "' + source + '" from the knowledge base?')) return;
  try {
    const res = await api("/documents?source=" + encodeURIComponent(source), { method: "DELETE" });
    showToast("Deleted " + res.chunks_deleted + " chunks from " + source + ".", false);
    await refreshHealth();
    await openKnowledgeBase();
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ---------------- Event wiring ---------------- */

$("btnSample").addEventListener("click", ingestSample);
$("btnUpload").addEventListener("click", () => $("fileInput").click());
$("btnAttach").addEventListener("click", () => $("fileInput").click());
$("fileInput").addEventListener("change", uploadFile);
$("btnAsk").addEventListener("click", sendMessage);

$("question").addEventListener("input", () => {
  autoGrow();
  updateSendButton();
});
$("question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    sendMessage();
  }
});

$("btnNew").addEventListener("click", startNewChat);
$("btnClearHistory").addEventListener("click", clearAllHistory);
$("btnSettings").addEventListener("click", openSettings);
$("threadSearch").addEventListener("input", renderHistory);

$("btnMetrics").addEventListener("click", () => {
  state.metricsOn = !state.metricsOn;
  localStorage.setItem(STORAGE.metrics, state.metricsOn ? "1" : "0");
  $("btnMetrics").classList.toggle("active", state.metricsOn);
});
$("btnHybrid").addEventListener("click", () => togglePill("btnHybrid", "hybridOn", STORAGE.hybrid));
$("btnRerank").addEventListener("click", () => togglePill("btnRerank", "rerankOn", STORAGE.rerank));
$("btnExpand").addEventListener("click", () => togglePill("btnExpand", "expandOn", STORAGE.expand));

$("settingsClose").addEventListener("click", closeSettings);
$("settingsDone").addEventListener("click", () => {
  localStorage.setItem(STORAGE.apiKey, $("settingsApiKey").value.trim());
  closeSettings();
  showToast("Settings saved.", false);
});
$("settingsClearChats").addEventListener("click", clearAllHistory);
$("settingsReset").addEventListener("click", resetSettings);
$("settingsTopK").addEventListener("input", () => {
  state.topK = Number($("settingsTopK").value);
  localStorage.setItem(STORAGE.topK, String(state.topK));
  syncSettingsControls();
});
$("settingsTemperature").addEventListener("change", updateTemperature);
$("settingsHybrid").addEventListener("change", () => togglePill("btnHybrid", "hybridOn", STORAGE.hybrid));
$("settingsRerank").addEventListener("change", () => togglePill("btnRerank", "rerankOn", STORAGE.rerank));
$("settingsExpand").addEventListener("change", () => togglePill("btnExpand", "expandOn", STORAGE.expand));

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    $("question").value = button.dataset.q || "";
    autoGrow();
    updateSendButton();
    sendMessage();
  });
});

$("messages").addEventListener("click", (event) => {
  const copyBtn = event.target.closest('[data-action="copy"]');
  if (copyBtn) {
    const row = copyBtn.closest(".msg");
    const msg = row ? state.messages[Number(row.dataset.index)] : null;
    if (msg && msg.content) copyToClipboard(msg.content, "Answer copied.");
    return;
  }
  const cite = event.target.closest(".cite");
  if (cite) {
    const row = cite.closest(".msg");
    const num = cite.dataset.cite;
    const details = row ? row.querySelector(".msg-sources") : null;
    if (!details) return;
    details.open = true;
    const source = details.querySelector('.source[data-source-index="' + num + '"]');
    if (source) {
      source.classList.add("highlight");
      source.scrollIntoView({ behavior: "smooth", block: "nearest" });
      setTimeout(() => source.classList.remove("highlight"), 1600);
    }
  }
});

$("navChat").addEventListener("click", () => {
  $("question").focus();
  scrollToBottom();
});
$("navKnowledge").addEventListener("click", openKnowledgeBase);
$("kbClose").addEventListener("click", () => $("kbModal").classList.add("hidden"));
$("kbModal").addEventListener("click", (event) => {
  if (event.target === $("kbModal")) $("kbModal").classList.add("hidden");
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") $("kbModal").classList.add("hidden");
  if (!(event.ctrlKey || event.metaKey)) return;
  const key = event.key.toLowerCase();
  if (key === "k") {
    event.preventDefault();
    $("threadSearch").focus();
  } else if (key === "n") {
    event.preventDefault();
    startNewChat();
  }
});

/* ---------------- Init ---------------- */

async function init() {
  $("btnMetrics").classList.toggle("active", state.metricsOn);
  renderMessages(false);
  renderHistory();
  refreshHealth();
  setInterval(refreshHealth, 5000);

  try {
    await refreshConversations();
  } catch (err) {
    renderHistoryError(err.message);
  }

  const saved = localStorage.getItem(STORAGE.conversation);
  if (saved) {
    try {
      const data = await api("/conversations/" + encodeURIComponent(saved));
      state.conversationId = data.id;
      state.messages = data.messages || [];
      renderMessages(false);
      renderHistory();
    } catch (err) {
      localStorage.removeItem(STORAGE.conversation);
      state.conversationId = null;
    }
  }
  $("question").focus();
}

init();
