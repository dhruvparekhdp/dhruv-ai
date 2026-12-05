/* Jarvis PWA client.
 *
 * No framework, no build step — this ships as-is and installs to the iPhone
 * home screen. Phase 2 replaces it with Ionic + Angular against the same API.
 *
 * The passcode is exchanged once for a session token, which lives in
 * localStorage: sent as a bearer token on REST calls, and as a query
 * parameter on the WebSocket (browsers can't set headers on a WS handshake).
 * The passcode itself is not stored.
 */

(() => {
  "use strict";

  const TOKEN_KEY = "jarvis.token";
  const TOKEN_EXPIRES_KEY = "jarvis.token_expires";
  // Older builds stored the passcode itself. It is exchanged for a token on
  // the next load and then removed.
  const PASSCODE_KEY = "jarvis.passcode";
  const SESSION_KEY = "jarvis.session";

  const $ = (id) => document.getElementById(id);
  const el = {
    lock: $("lock"), lockForm: $("lock-form"), lockInput: $("lock-input"), lockError: $("lock-error"),
    app: $("app"), greeting: $("greeting"), subtitle: $("subtitle"), banner: $("banner"),
    moodScale: $("mood-scale"), moodNote: $("mood-note"), moodSubmit: $("mood-submit"),
    moodTrend: $("mood-trend"), trendBars: $("trend-bars"), trendAvg: $("trend-avg"),
    messages: $("messages"), chatForm: $("chat-form"), chatInput: $("chat-input"),
    sessionList: $("session-list"), newChat: $("new-chat"),
    logsToggle: $("logs-toggle"), logsPanel: $("logs-panel"), logs: $("logs"),
    logoutBtn: $("logout-btn"),
    stats: $("stats"), exportBtn: $("export-btn"),
    engineBadge: $("engine-badge"), storageBadge: $("storage-badge"),
    missionForm: $("mission-form"), missionInput: $("mission-input"), missionList: $("mission-list"),
    workshopForm: $("workshop-form"), workshopMission: $("workshop-mission"),
    workshopTask: $("workshop-task"), workshopUrl: $("workshop-url"),
    workshopList: $("workshop-list"), workshopRefresh: $("workshop-refresh"),
    workshopGrants: $("workshop-grants"), workshopDetail: $("workshop-detail"),
    taskForm: $("task-form"), taskTitle: $("task-title"), taskDue: $("task-due"), taskList: $("task-list"),
    alertList: $("alert-list"),
    approvals: $("approvals"), approvalList: $("approval-list"),
    memoryForm: $("memory-search-form"), memoryQuery: $("memory-query"),
    memoryClear: $("memory-clear"), memoryScopeSelect: $("memory-scope-select"),
    memoryScopes: $("memory-scopes"), memoryMethod: $("memory-method"),
    memoryList: $("memory-list"), memoryAddForm: $("memory-add-form"),
    memoryNewKey: $("memory-new-key"), memoryNewValue: $("memory-new-value"),
    candidateList: $("candidate-list"), episodeList: $("episode-list"),
    briefingStatus: $("briefing-status"),
    datasetUploadForm: $("dataset-upload-form"), datasetFiles: $("dataset-files"),
    datasetFolder: $("dataset-folder"), datasetStatus: $("dataset-status"),
    datasetList: $("dataset-list"), datasetRefresh: $("dataset-refresh"),
    datasetSearchForm: $("dataset-search-form"), datasetQuery: $("dataset-query"),
    datasetResults: $("dataset-results"),
    todoVerdict: $("todo-verdict"), todoNext: $("todo-next"), todoAddForm: $("todo-add-form"),
    todoTitle: $("todo-title"), todoList: $("todo-list"),
    todoTracks: $("todo-tracks"), todoFilters: $("todo-filters"),
    todoTrack: $("todo-track"), todoPriority: $("todo-priority"), todoDue: $("todo-due"),
  };

  let token = localStorage.getItem(TOKEN_KEY) || "";
  let sessionId = null;
  let claudeBatchId = localStorage.getItem("jarvis.claude_batch") || "";
  let selectedMood = null;
  let socket = null;
  let keepSocket = false;
  let socketRetryMs = 1000;
  let socketRetryTimer = null;
  let socketHeartbeat = null;
  let socketWasConnected = false;

  const PAGE_INFO = {
    overview: ["COMMAND CENTER", "Overview", "Your personal control plane, at a glance."],
    assistant: ["CONVERSATION", "Assistant", "Chat, check in, and rate each answer."],
    missions: ["ORCHESTRATION", "Missions", "Delegate bounded work and follow every task."],
    tasks: ["PERSONAL WORK", "Tasks & todos", "Keep commitments and the next action together."],
    memory: ["PERSONAL CONTEXT", "Memory", "Inspect, search, correct, and remove remembered facts."],
    approvals: ["HUMAN CONTROL", "Approvals", "Review any risky action before it runs."],
    alerts: ["SERVICE HEALTH", "Alerts & health", "Review trading alerts, adapters, and watcher setup."],
    fleet: ["CONNECTED MACHINES", "Fleet & devices", "See enrolled nodes and companion reports."],
    agents: ["ORCHESTRATION LAYER", "Agents & tools", "Understand who can act and which tools each agent can use."],
    providers: ["MODEL ROUTING", "AI gateway", "Manage provider credentials, models, and compatible endpoints."],
    agency: ["CLIENT WORKSPACE", "Agency studio", "A visual entry point for the agency APIs already in the backend."],
    insights: ["OBSERVABILITY", "Insights", "Usage, cost estimates, feedback, and live events."],
    setup: ["INSTALLATION GUIDE", "Setup walkthrough", "A practical path from first local run to private AWS hosting."],
    changelog: ["PROJECT HISTORY", "Change log", "What shipped, when it shipped, and what remains planned."],
  };
  const validPages = new Set(Object.keys(PAGE_INFO));
  let activePage = "overview";

  function setPage(page, updateHash = true) {
    if (!validPages.has(page)) page = "overview";
    activePage = page;
    document.querySelectorAll("[data-page]").forEach((node) => {
      const active = node.dataset.page === page;
      node.dataset.active = active ? "true" : "false";
      node.setAttribute("aria-hidden", active ? "false" : "true");
    });
    document.querySelectorAll("[data-page-target]").forEach((button) => {
      const active = button.dataset.pageTarget === page;
      button.classList.toggle("active", active);
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    const info = PAGE_INFO[page];
    $("page-kicker").textContent = info[0];
    $("page-heading").textContent = info[1];
    $("page-description").textContent = info[2];
    if (updateHash) history.replaceState(null, "", `#${page}`);
    if (page === "assistant") refreshSessions();
    if (page === "approvals") refreshApprovals();
    if (page === "missions") refreshMissions();
    if (page === "tasks") { refreshTasks(); loadTodos(); }
    if (page === "memory") loadMemory();
    if (page === "alerts") { refreshAlerts(); refreshAdapters(); }
    if (page === "fleet") { refreshFleet(); refreshDevices(); }
    if (page === "agents") { refreshAgents(); refreshTools(); refreshSkillRequests(); }
    if (page === "insights") {
      refreshUsage();
      if (claudeBatchId) loadClaudeBatch(claudeBatchId);
    }
    if (page === "providers") refreshProviderStatus();
    if (page === "agency" && token) refreshAgency();
  }

  document.querySelectorAll("[data-page-target]").forEach((button) => {
    button.addEventListener("click", () => setPage(button.dataset.pageTarget));
  });
  document.querySelectorAll("[data-go-page]").forEach((button) => {
    button.addEventListener("click", () => setPage(button.dataset.goPage));
  });
  // Brand / hash links and the live-telemetry icon must keep the sidebar
  // [active] marker in sync with the visible page.
  document.querySelectorAll('a[href^="#"]').forEach((link) => {
    link.addEventListener("click", (event) => {
      const page = (link.getAttribute("href") || "").slice(1);
      if (!validPages.has(page)) return;
      event.preventDefault();
      setPage(page);
    });
  });
  window.addEventListener("hashchange", () => setPage(location.hash.slice(1), false));
  setPage(validPages.has(location.hash.slice(1)) ? location.hash.slice(1) : "overview", false);

  // ---------------------------------------------------------------- utils

  const escapeHtml = (s) =>
    String(s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function safeHref(url) {
    const value = String(url || "").trim();
    if (/^https?:\/\//i.test(value) || value.startsWith("mailto:")) return value;
    return "";
  }

  function renderInlineMarkdown(escaped) {
    // Input must already be HTML-escaped. Tokens use placeholders so later
    // passes cannot re-interpret user text as markup.
    let text = escaped;
    text = text.replace(/`([^`]+)`/g, (_, code) => `<code class="md-inline">${code}</code>`);
    text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/(^|[^*\w])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
    text = text.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, href) => {
      const safe = safeHref(href);
      if (!safe) return label;
      return `<a href="${escapeHtml(safe)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    });
    text = text.replace(/\[(\d+)\]/g, '<a class="md-cite" href="#source-$1" rel="noopener noreferrer">[$1]</a>');
    return text;
  }

  function renderMarkdown(raw) {
    const source = String(raw ?? "");
    const codeBlocks = [];
    const withPlaceholders = source.replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, lang, body) => {
      const index = codeBlocks.length;
      codeBlocks.push({ lang: lang || "", body: body.replace(/\n$/, "") });
      return `\u0000CODE${index}\u0000`;
    });
    const lines = withPlaceholders.split("\n");
    const html = [];
    let listType = null;

    const closeList = () => {
      if (listType) {
        html.push(listType === "ol" ? "</ol>" : "</ul>");
        listType = null;
      }
    };

    lines.forEach((line) => {
      const codeMatch = line.match(/^\u0000CODE(\d+)\u0000$/);
      if (codeMatch) {
        closeList();
        const block = codeBlocks[Number(codeMatch[1])];
        const lang = escapeHtml(block.lang);
        const code = escapeHtml(block.body);
        html.push(
          `<div class="md-code">` +
            `<div class="md-code-head"><span>${lang || "code"}</span>` +
            `<button type="button" class="ghost md-copy" data-code-index="${codeMatch[1]}">Copy</button></div>` +
            `<pre><code>${code}</code></pre></div>`,
        );
        return;
      }

      const heading = line.match(/^(#{1,3})\s+(.+)$/);
      if (heading) {
        closeList();
        const level = heading[1].length;
        html.push(`<h${level} class="md-h">${renderInlineMarkdown(escapeHtml(heading[2]))}</h${level}>`);
        return;
      }

      const ul = line.match(/^[-*]\s+(.+)$/);
      if (ul) {
        if (listType !== "ul") {
          closeList();
          html.push("<ul class=\"md-list\">");
          listType = "ul";
        }
        html.push(`<li>${renderInlineMarkdown(escapeHtml(ul[1]))}</li>`);
        return;
      }

      const ol = line.match(/^\d+\.\s+(.+)$/);
      if (ol) {
        if (listType !== "ol") {
          closeList();
          html.push("<ol class=\"md-list\">");
          listType = "ol";
        }
        html.push(`<li>${renderInlineMarkdown(escapeHtml(ol[1]))}</li>`);
        return;
      }

      if (!line.trim()) {
        closeList();
        html.push("<br>");
        return;
      }

      closeList();
      html.push(`<p class="md-p">${renderInlineMarkdown(escapeHtml(line))}</p>`);
    });
    closeList();
    return html.join("");
  }

  function bindMarkdownCopies(root, raw) {
    const blocks = [];
    String(raw ?? "").replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, _lang, body) => {
      blocks.push(body.replace(/\n$/, ""));
      return "";
    });
    root.querySelectorAll(".md-copy").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const index = Number(btn.dataset.codeIndex || "-1");
        const text = blocks[index] || "";
        try {
          await navigator.clipboard.writeText(text);
          btn.textContent = "Copied";
          setTimeout(() => { btn.textContent = "Copy"; }, 1200);
        } catch (_) {
          btn.textContent = "Copy failed";
          setTimeout(() => { btn.textContent = "Copy"; }, 1200);
        }
      });
    });
  }

  function authHeaders() {
    return token ? { Authorization: `Bearer ${token}` } : {};
  }

  function expireSession() {
    clearToken();
    showLock("Session expired — enter your passcode.");
  }

  async function api(path, { method = "GET", body } = {}) {
    const res = await fetch(path, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
      },
      body: body ? JSON.stringify(body) : undefined,
    });

    if (res.status === 401) {
      expireSession();
      const err = new Error("Session expired. Sign in again.");
      err.unauthorized = true;
      throw err;
    }
    if (res.status === 429) {
      const err = new Error("Too many attempts. Try again in a little while.");
      err.locked = true;
      throw err;
    }
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const data = await res.json();
        if (data.detail) detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      } catch (_) { /* non-JSON error body */ }
      throw new Error(detail);
    }
    return res.json();
  }

  async function uploadApi(path, formData) {
    const res = await fetch(path, {
      method: "POST", headers: authHeaders(), body: formData,
    });
    if (res.status === 401) {
      expireSession();
      const err = new Error("Session expired. Sign in again.");
      err.unauthorized = true;
      throw err;
    }
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || `Upload failed (${res.status})`);
    }
    return res.json();
  }

  async function binaryApi(path, body, contentType) {
    const res = await fetch(path, {
      method: "POST",
      headers: { ...authHeaders(), "Content-Type": contentType },
      body,
    });
    if (res.status === 401) {
      expireSession();
      const err = new Error("Session expired. Sign in again.");
      err.unauthorized = true;
      throw err;
    }
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || `Request failed (${res.status})`);
    }
    return res.json();
  }

  // ----------------------------------------------------------- lock screen

  function showLock(message = "") {
    el.lockError.textContent = message;
    el.lock.classList.remove("hidden");
    el.app.classList.add("hidden");
    el.lockInput.value = "";
    el.lockInput.focus();
  }

  function clearToken() {
    token = "";
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(TOKEN_EXPIRES_KEY);
    localStorage.removeItem(PASSCODE_KEY);
    stopSocket();
  }

  async function login(candidate) {
    const res = await fetch("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ passcode: candidate }),
    });
    if (res.status === 429) {
      const err = new Error("Too many attempts. Try again in a little while.");
      err.locked = true;
      throw err;
    }
    if (res.status === 401) {
      const err = new Error("Unauthorized");
      err.unauthorized = true;
      throw err;
    }
    if (!res.ok) throw new Error(`Couldn't reach Jarvis (${res.status})`);
    const data = await res.json();
    token = data.token || "";
    localStorage.setItem(TOKEN_KEY, token);
    if (data.expires_at) localStorage.setItem(TOKEN_EXPIRES_KEY, data.expires_at);
    localStorage.removeItem(PASSCODE_KEY);
    return data;
  }

  el.lockForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const candidate = el.lockInput.value.trim();
    if (!candidate) return;
    el.lockError.textContent = "";
    try {
      await login(candidate);
      el.lock.classList.add("hidden");
      el.app.classList.remove("hidden");
      await boot();
    } catch (err) {
      clearToken();
      const message = err.locked
        ? err.message
        : err.unauthorized
          ? "Wrong passcode."
          : `Couldn't reach Jarvis: ${err.message}`;
      showLock(message);
    }
  });

  el.logoutBtn.addEventListener("click", async () => {
    try {
      await api("/api/v1/auth/logout", { method: "POST" });
    } catch (_) { /* drop the local token either way */ }
    clearToken();
    showLock();
  });

  const passcodeChangeForm = document.getElementById("passcode-change-form");
  if (passcodeChangeForm) {
    passcodeChangeForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const next = document.getElementById("server-passcode-new");
      const confirm = document.getElementById("server-passcode-confirm");
      const submit = document.getElementById("passcode-change-submit");
      const status = document.getElementById("passcode-change-status");
      status.textContent = "";
      if (next.value.length < 20) {
        status.textContent = "Use at least 20 characters.";
        return;
      }
      if (next.value !== confirm.value) {
        status.textContent = "The passcodes don't match.";
        return;
      }
      submit.disabled = true;
      submit.textContent = "Saving…";
      try {
        await api("/api/v1/auth/passcode", { method: "POST", body: { new_passcode: next.value } });
        next.value = "";
        confirm.value = "";
        status.textContent = "Passcode updated. Sign in again with the new passcode.";
        clearToken();
        window.setTimeout(() => showLock("Passcode updated. Sign in with the new passcode."), 900);
      } catch (error) {
        status.textContent = error.message || "Couldn't update the passcode.";
      } finally {
        submit.disabled = false;
        submit.textContent = "Save passcode";
      }
    });
  }

  // ------------------------------------------------------------- messages

  function addMessage(text, role) {
    const node = document.createElement("div");
    node.className = `msg ${role}`;
    // Only assistant replies render Markdown. User text and errors stay plain
    // so a prompt cannot inject markup into the transcript chrome.
    if (role === "jarvis" || role.startsWith("jarvis ")) {
      if (role.includes("pending")) {
        node.textContent = text;
      } else {
        node.classList.add("md");
        node.innerHTML = renderMarkdown(text);
        bindMarkdownCopies(node, text);
      }
    } else {
      node.textContent = text;
    }
    el.messages.appendChild(node);
    el.messages.scrollTop = el.messages.scrollHeight;
    return node;
  }

  function addMeta(trajectoryId, provider, latencyMs) {
    const meta = document.createElement("div");
    meta.className = "msg-meta";
    meta.innerHTML =
      `<span>${escapeHtml(provider || "jarvis")}${latencyMs != null ? ` · ${latencyMs}ms` : ""}</span>` +
      `<button class="rate-btn" data-rating="1" aria-label="Good reply" aria-pressed="false">👍</button>` +
      `<button class="rate-btn" data-rating="-1" aria-label="Bad reply" aria-pressed="false">👎</button>`;

    meta.querySelectorAll(".rate-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const rating = Number(btn.dataset.rating);
        try {
          await api("/api/v1/feedback", { method: "POST", body: { trajectory_id: trajectoryId, rating } });
          meta.querySelectorAll(".rate-btn").forEach((b) => {
            b.classList.remove("rated");
            b.setAttribute("aria-pressed", "false");
          });
          btn.classList.add("rated");
          btn.setAttribute("aria-pressed", "true");
          refreshStats();
        } catch (err) {
          pushLog("error", `Feedback failed: ${err.message}`);
        }
      });
    });

    el.messages.appendChild(meta);
    el.messages.scrollTop = el.messages.scrollHeight;
  }

  async function loadSessionTranscript(id) {
    if (!id) return;
    try {
      const data = await api(`/api/v1/session/${encodeURIComponent(id)}/messages`);
      el.messages.replaceChildren();
      (data.messages || []).forEach((turn) => {
        if (turn.user) addMessage(turn.user, "user");
        if (turn.assistant) {
          addMessage(turn.assistant, "jarvis");
          if (turn.trajectory_id) addMeta(turn.trajectory_id, turn.provider, null);
        }
      });
    } catch (err) {
      pushLog("error", `Could not reload chat transcript: ${err.message}`);
    }
  }

  function sessionTitle(session) {
    const title = (session.title || "").trim();
    if (title) return title;
    return `Chat ${(session.session_id || "").slice(-6) || "untitled"}`;
  }

  function groupSessions(sessions) {
    const groups = new Map();
    (sessions || []).forEach((session) => {
      const key = (session.group_name || "").trim() || "Ungrouped";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(session);
    });
    return [...groups.entries()].sort(([a], [b]) => {
      if (a === "Ungrouped") return 1;
      if (b === "Ungrouped") return -1;
      return a.localeCompare(b);
    });
  }

  async function selectSession(id, { reload = true } = {}) {
    if (!id) return;
    sessionId = id;
    localStorage.setItem(SESSION_KEY, sessionId);
    if (reload) await loadSessionTranscript(sessionId);
    refreshSessions();
  }

  async function startNewChat() {
    try {
      const created = await api("/api/v1/session/start", {
        method: "POST",
        body: {
          client_type: window.matchMedia("(display-mode: standalone)").matches ? "IOS_PWA" : "WEB_PWA",
          user_agent: navigator.userAgent,
          title: "New chat",
        },
      });
      el.messages.replaceChildren();
      await selectSession(created.session_id, { reload: false });
    } catch (err) {
      pushLog("error", `Could not start a new chat: ${err.message}`);
    }
  }

  async function renameSession(session, button) {
    const next = window.prompt("Rename chat", sessionTitle(session));
    if (next === null) return;
    const title = next.trim();
    if (!title) {
      pushLog("error", "Chat title must not be empty.");
      return;
    }
    button.disabled = true;
    try {
      await api(`/api/v1/session/${encodeURIComponent(session.session_id)}`, {
        method: "PATCH",
        body: { title },
      });
      await refreshSessions();
    } catch (err) {
      pushLog("error", `Could not rename chat: ${err.message}`);
    } finally {
      button.disabled = false;
    }
  }

  async function refreshSessions() {
    if (!el.sessionList || !token) return;
    try {
      const data = await api("/api/v1/sessions?limit=50");
      const sessions = data.sessions || [];
      el.sessionList.replaceChildren();
      if (!sessions.length) {
        el.sessionList.appendChild(emptyState("No saved chats yet."));
        return;
      }
      groupSessions(sessions).forEach(([groupName, items]) => {
        const group = document.createElement("div");
        group.className = "session-group";
        const heading = document.createElement("div");
        heading.className = "session-group-name";
        heading.textContent = groupName;
        group.appendChild(heading);
        items.forEach((session) => {
          const row = document.createElement("div");
          row.className = `session-row${session.session_id === sessionId ? " active" : ""}`;
          const open = document.createElement("button");
          open.type = "button";
          open.className = "session-open";
          open.textContent = sessionTitle(session);
          open.title = session.session_id;
          open.addEventListener("click", () => selectSession(session.session_id));
          const rename = document.createElement("button");
          rename.type = "button";
          rename.className = "ghost session-rename";
          rename.textContent = "Rename";
          rename.addEventListener("click", (event) => {
            event.stopPropagation();
            renameSession(session, rename);
          });
          row.append(open, rename);
          group.appendChild(row);
        });
        el.sessionList.appendChild(group);
      });
    } catch (err) {
      el.sessionList.replaceChildren(emptyState(`Sessions unavailable: ${err.message}`));
    }
  }

  el.newChat?.addEventListener("click", startNewChat);

  // ----------------------------------------------------------------- mood

  function renderMoodScale(scale) {
    el.moodScale.innerHTML = "";
    scale.forEach(({ score, label, emoji }) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mood-btn";
      btn.innerHTML = `${emoji}<span>${escapeHtml(label)}</span>`;
      btn.setAttribute("aria-label", `${label} (${score} of 5)`);
      btn.addEventListener("click", () => {
        selectedMood = score;
        [...el.moodScale.children].forEach((c) => c.classList.remove("selected"));
        btn.classList.add("selected");
        el.moodSubmit.disabled = false;
      });
      el.moodScale.appendChild(btn);
    });
  }

  el.moodSubmit.addEventListener("click", async () => {
    if (selectedMood === null) return;
    const note = el.moodNote.value.trim();
    const score = selectedMood;

    el.moodSubmit.disabled = true;
    el.moodSubmit.textContent = "Checking in…";
    addMessage(note ? `Mood ${score}/5 — ${note}` : `Mood ${score}/5`, "user");
    const pending = addMessage("…", "jarvis pending");

    try {
      const data = await api("/api/v1/mood", { method: "POST", body: { session_id: sessionId, score, note } });
      pending.remove();
      addMessage(data.response, "jarvis");
      addMeta(data.trajectory_id, data.provider, data.latency_ms);
      el.moodNote.value = "";
      selectedMood = null;
      [...el.moodScale.children].forEach((c) => c.classList.remove("selected"));
      loadTrend();
      refreshStats();
    } catch (err) {
      pending.remove();
      addMessage(`Check-in failed: ${err.message}`, "error");
    } finally {
      el.moodSubmit.textContent = "Check in";
      el.moodSubmit.disabled = selectedMood === null;
    }
  });

  async function loadTrend() {
    try {
      const data = await api("/api/v1/mood/history?limit=14");
      if (!data.count) { el.moodTrend.classList.add("hidden"); return; }

      el.trendBars.innerHTML = "";
      // API returns newest first; show oldest -> newest left to right.
      data.entries.slice().reverse().forEach((entry) => {
        const bar = document.createElement("div");
        bar.className = "trend-bar";
        bar.style.height = `${(entry.mood_score / 5) * 100}%`;
        bar.title = `${entry.mood_label} (${entry.mood_score}/5)`;
        el.trendBars.appendChild(bar);
      });
      el.trendAvg.textContent = `avg ${data.average}`;
      el.moodTrend.classList.remove("hidden");
    } catch (err) {
      pushLog("error", `Mood trend unavailable: ${err.message}`);
    }
  }

  // ----------------------------------------------------------------- chat

  el.chatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const prompt = el.chatInput.value.trim();
    if (!prompt) return;

    el.chatInput.value = "";
    addMessage(prompt, "user");
    const pending = addMessage("Thinking…", "jarvis pending");
    el.chatForm.querySelector("button")?.setAttribute("disabled", "true");

    try {
      const data = await api("/api/v1/command", { method: "POST", body: { session_id: sessionId, prompt } });
      pending.remove();
      addMessage(data.response, "jarvis");
      addMeta(data.trajectory_id, data.provider, data.latency_ms);
      refreshStats();
    } catch (err) {
      pending.remove();
      if (err.unauthorized) return;
      addMessage(`Failed: ${err.message}`, "error");
    } finally {
      el.chatForm.querySelector("button")?.removeAttribute("disabled");
    }
  });

  // ------------------------------------------------------------- missions

  const MISSION_POLL_MS = 2500;
  let missionPollTimer = null;

  el.missionForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const goal = el.missionInput.value.trim();
    if (!goal) return;

    el.missionInput.value = "";
    pushLog("mission", `Creating mission: ${goal}`);
    try {
      await api("/api/v1/missions", { method: "POST", body: { session_id: sessionId, goal } });
      refreshMissions();
      // Missions run in the background, so poll while any is still active.
      startMissionPolling();
    } catch (err) {
      pushLog("error", `Mission failed to start: ${err.message}`);
    }
  });

  function startMissionPolling() {
    if (missionPollTimer) return;
    missionPollTimer = setInterval(async () => {
      const active = await refreshMissions();
      if (!active) { clearInterval(missionPollTimer); missionPollTimer = null; }
    }, MISSION_POLL_MS);
  }

  const ACTIVE_STATUSES = new Set(["PLANNING", "RUNNING", "WAITING", "NEEDS_APPROVAL"]);

  async function refreshMissions() {
    let anyActive = false;
    try {
      const list = await api("/api/v1/missions?limit=25");
      $("mission-nav-count").textContent = list.missions.length ? String(list.missions.length) : "";
      el.missionList.innerHTML = "";
      if (!list.missions.length) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        empty.textContent = "No missions yet. Give Jarvis a goal above to start one.";
        el.missionList.appendChild(empty);
      } else {
        const details = await Promise.all(
          list.missions.map((summary) =>
            api(`/api/v1/missions/${encodeURIComponent(summary.mission_id)}`).catch((err) => ({
              ...summary,
              error: summary.error || err.message,
              tasks: summary.tasks || [],
            }))
          )
        );
        for (const full of details) {
          if (ACTIVE_STATUSES.has(full.status)) anyActive = true;
          el.missionList.appendChild(renderMission(full));
        }
      }
    } catch (err) {
      pushLog("error", `Could not load missions: ${err.message}`);
    }
    refreshApprovals();
    refreshTasks();
    refreshAlerts();
    return anyActive;
  }

  let workshopId = "";

  function workshopNote(text) {
    el.workshopDetail.textContent = text;
  }

  async function workshopPost(path, body = {}) {
    return api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}${path}`, {
      method: "POST", body,
    });
  }

  function workshopButton(label, onClick, danger = false) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = danger ? "ghost danger" : "ghost";
    button.textContent = label;
    button.addEventListener("click", onClick);
    return button;
  }

  async function refreshWorkshopGrants() {
    if (!workshopId) return;
    try {
      const data = await api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}/grants`);
      (data.grants || []).filter((grant) => grant.revoked !== "yes").forEach((grant) => {
        const label = `Revoke ${grant.category || grant.grant_id}`;
        el.workshopGrants.appendChild(workshopButton(label, async () => {
          try {
            await workshopPost(`/grants/${encodeURIComponent(grant.grant_id)}/revoke`, {});
            workshopNote(`Revoked ${grant.grant_id}.`);
            await renderWorkshopActions();
          } catch (err) {
            workshopNote(err.message);
          }
        }, true));
      });
    } catch (err) {
      workshopNote(`Grants unavailable: ${err.message}`);
    }
  }

  async function renderWorkshopActions() {
    el.workshopGrants.innerHTML = "";
    if (!workshopId) {
      workshopNote("Select or create a workspace to enable controls.");
      return;
    }
    ["repository_read", "workspace_write", "build_test"].forEach((category) => {
      el.workshopGrants.appendChild(workshopButton(`Grant ${category}`, async () => {
        try {
          await workshopPost("/grants", { category });
          workshopNote(`Granted ${category}.`);
          await renderWorkshopActions();
        } catch (err) {
          workshopNote(err.message);
        }
      }));
    });
    const actions = [
      ["Intake", async () => workshopPost("/intake", {})],
      ["Inspect", async () => api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}/inspect`)],
      ["Diff", async () => api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}/diff`)],
      ["Patch…", async () => {
        const diff = window.prompt("Unified diff to apply");
        if (diff === null) return null;
        return workshopPost("/patch", { diff });
      }],
      ["Check", async () => workshopPost("/checks", { profile: "python-compile" })],
      ["Repair", async () => workshopPost("/repair", { profiles: ["python-compile"] })],
      ["Pause", async () => workshopPost("/pause", {})],
      ["Resume", async () => workshopPost("/resume", {})],
      ["Cancel", async () => workshopPost("/cancel", {})],
      ["Cleanup preview", async () => api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}/cleanup`)],
      ["Cleanup", async () => {
        if (!window.confirm("Confirm workspace cleanup?")) return null;
        return workshopPost("/cleanup", { confirm: true });
      }],
    ];
    actions.forEach(([label, runner]) => {
      el.workshopGrants.appendChild(workshopButton(label, async () => {
        try {
          const data = await runner();
          if (data == null) return;
          workshopNote(JSON.stringify(data, null, 2));
          await loadWorkshopList();
        } catch (err) {
          workshopNote(err.message);
        }
      }, label === "Cancel" || label === "Cleanup"));
    });
    await refreshWorkshopGrants();
  }

  async function selectWorkshop(workspace) {
    workshopId = workspace.workspace_id;
    workshopNote(`Selected ${workshopId} · state ${workspace.state}.`);
    if (workspace.mission_id) el.workshopMission.value = workspace.mission_id;
    if (workspace.task_id) el.workshopTask.value = workspace.task_id;
    await renderWorkshopActions();
    await loadWorkshopList();
  }

  async function loadWorkshopList() {
    if (!el.workshopList) return;
    const taskId = el.workshopTask.value.trim();
    if (!taskId) {
      el.workshopList.replaceChildren(emptyState("Enter a task id, then List, to load workspaces for that task."));
      return;
    }
    try {
      const data = await api(`/api/v1/project-workspaces?task_id=${encodeURIComponent(taskId)}`);
      const rows = data.workspaces || [];
      el.workshopList.replaceChildren();
      if (!rows.length) {
        el.workshopList.appendChild(emptyState("No project workspaces for this task yet."));
        return;
      }
      rows.forEach((workspace) => {
        const row = moduleRow(
          workspace.workspace_id,
          `${workspace.state || "unknown"} · mission ${workspace.mission_id || "—"}`,
          String(workspace.state || "READY").toUpperCase(),
          workspace.workspace_id === workshopId ? "" : "offline",
        );
        row.style.cursor = "pointer";
        row.addEventListener("click", () => selectWorkshop(workspace));
        el.workshopList.appendChild(row);
      });
    } catch (err) {
      el.workshopList.replaceChildren(emptyState(`Workspace list unavailable: ${err.message}`));
    }
  }

  el.workshopRefresh?.addEventListener("click", loadWorkshopList);

  el.workshopForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const missionId = el.workshopMission.value.trim();
    const taskId = el.workshopTask.value.trim();
    if (!missionId || !taskId) {
      workshopNote("Mission id and task id are required.");
      return;
    }
    try {
      const created = await api("/api/v1/project-workspaces", {
        method: "POST",
        body: {
          mission_id: missionId,
          task_id: taskId,
          source_url: el.workshopUrl.value.trim(),
        },
      });
      workshopId = created.workspace.workspace_id;
      workshopNote(`Workspace ${workshopId} is ${created.workspace.state}. Nothing has been cloned or run.`);
      await renderWorkshopActions();
      await loadWorkshopList();
    } catch (err) {
      workshopNote(err.message);
    }
  });

  el.taskForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = el.taskTitle.value.trim();
    if (!title) return;
    // datetime-local has no zone. The field is labelled IST, and a zone-less
    // value is read as IST by the API. Sending it with a Z would make it UTC.
    const due = el.taskDue.value ? el.taskDue.value : null;
    try {
      await api("/api/v1/tasks", { method: "POST", body: { title, due_at: due } });
      el.taskTitle.value = "";
      el.taskDue.value = "";
      refreshTasks();
    } catch (err) {
      pushLog("error", `Could not add task: ${err.message}`);
    }
  });

  async function refreshTasks() {
    try {
      const list = await api("/api/v1/tasks");
      el.taskList.innerHTML = "";
      if (!list.tasks.length) {
        el.taskList.textContent = "No open tasks.";
        return;
      }
      for (const task of list.tasks) {
        el.taskList.appendChild(renderTask(task));
      }
    } catch (err) {
      pushLog("error", `Could not load tasks: ${err.message}`);
    }
  }

  function renderTask(task) {
    const item = document.createElement("article");
    item.className = "task-item";
    if (task.status === "suggested") {
      const flag = document.createElement("span");
      flag.className = "task-suggested";
      flag.textContent = "Suggested";
      item.appendChild(flag);
    }
    const title = document.createElement("strong");
    title.textContent = task.title;
    item.appendChild(title);
    const meta = document.createElement("p");
    const due = task.due_at_ist ? `Due ${task.due_at_ist}` : "No due time";
    const tags = (task.tags || []).join(", ");
    meta.textContent = tags ? `${due} · ${tags}` : due;
    item.appendChild(meta);
    const actions = document.createElement("div");
    actions.className = "task-actions";
    if (task.status === "suggested") {
      actions.appendChild(taskButton("Accept", () => postTask(task.task_id, "accept")));
    } else if (task.status === "open") {
      actions.appendChild(taskButton("Complete", () => postTask(task.task_id, "complete")));
    }
    item.appendChild(actions);
    return item;
  }

  function taskButton(label, onClick) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "primary";
    button.textContent = label;
    button.addEventListener("click", onClick);
    return button;
  }

  async function postTask(taskId, action) {
    try {
      await api(`/api/v1/tasks/${encodeURIComponent(taskId)}/${action}`, { method: "POST" });
      refreshTasks();
    } catch (err) {
      pushLog("error", `Could not ${action} task: ${err.message}`);
    }
  }

  async function refreshAlerts() {
    try {
      const list = await api("/api/v1/alerts");
      el.alertList.innerHTML = "";
      if (!list.alerts.length) {
        el.alertList.textContent = "No alerts.";
        return;
      }
      for (const alert of list.alerts) {
        const item = document.createElement("article");
        item.className = "alert-item";
        const sev = document.createElement("span");
        sev.className = `sev sev-${alert.severity || "info"}`;
        sev.textContent = alert.severity || "info";
        const title = document.createElement("strong");
        title.textContent = alert.title || "";
        const body = document.createElement("p");
        body.textContent = alert.body || "";
        item.append(sev, title, body);
        el.alertList.appendChild(item);
      }
    } catch (err) {
      pushLog("error", `Could not load alerts: ${err.message}`);
    }
  }

  function renderMission(mission) {
    const node = document.createElement("div");
    node.className = "mission";

    const status = (mission.status || "").toLowerCase();
    const percent = mission.progress ? mission.progress.percent : 0;

    const head = document.createElement("div");
    head.className = "mission-head";
    head.innerHTML =
      `<span class="mission-goal">${escapeHtml(mission.goal)}</span>` +
      `<span class="mission-status ${status}">${escapeHtml(mission.status)}</span>`;
    node.appendChild(head);

    const track = document.createElement("div");
    track.className = "progress-track";
    // Width goes through the CSSOM. An HTML style attribute would need
    // style-src 'unsafe-inline', which the page policy does not allow.
    const fill = document.createElement("div");
    fill.className = `progress-fill ${status}`;
    fill.style.width = `${Number(percent) || 0}%`;
    track.appendChild(fill);
    node.appendChild(track);

    if (mission.tasks && mission.tasks.length) {
      const list = document.createElement("div");
      list.className = "task-list";
      mission.tasks.forEach((task) => {
        const row = document.createElement("div");
        row.className = `task ${(task.status || "").toLowerCase()}`;
        const taskError = task.error ? ` — ${task.error}` : "";
        row.innerHTML =
          `<span class="task-dot"></span>` +
          `<span class="agent">${escapeHtml(task.agent_id)}</span>` +
          `<span>${escapeHtml(task.objective)}${escapeHtml(taskError)}</span>`;
        list.appendChild(row);
      });
      node.appendChild(list);
    }

    if (mission.error) {
      const err = document.createElement("div");
      err.className = "mission-error";
      err.textContent = mission.error;
      node.appendChild(err);
    }

    if (mission.summary) {
      const summary = document.createElement("div");
      summary.className = "mission-summary";
      summary.textContent = mission.summary;
      node.appendChild(summary);
    }

    const actions = document.createElement("div");
    actions.className = "mission-actions";
    if (ACTIVE_STATUSES.has(mission.status)) {
      const cancel = document.createElement("button");
      cancel.type = "button";
      cancel.className = "ghost danger";
      cancel.textContent = "Cancel";
      cancel.addEventListener("click", async () => {
        cancel.disabled = true;
        try {
          await api(`/api/v1/missions/${encodeURIComponent(mission.mission_id)}/cancel`, {
            method: "POST",
          });
          pushLog("mission", `Cancelled ${mission.mission_id}`);
          refreshMissions();
        } catch (err) {
          cancel.disabled = false;
          pushLog("error", `Cancel failed: ${err.message}`);
        }
      });
      actions.appendChild(cancel);
    }
    if (mission.status === "FAILED" || mission.status === "CANCELLED") {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "ghost";
      retry.textContent = "Retry";
      retry.addEventListener("click", async () => {
        retry.disabled = true;
        try {
          await api("/api/v1/missions", {
            method: "POST",
            body: { session_id: sessionId, goal: mission.goal },
          });
          pushLog("mission", `Retrying goal: ${mission.goal}`);
          refreshMissions();
          startMissionPolling();
        } catch (err) {
          retry.disabled = false;
          pushLog("error", `Retry failed: ${err.message}`);
        }
      });
      actions.appendChild(retry);
    }
    const details = document.createElement("button");
    details.type = "button";
    details.className = "ghost";
    details.textContent = "Details";
    const detailBox = document.createElement("pre");
    detailBox.className = "mission-detail hidden";
    details.addEventListener("click", async () => {
      if (!detailBox.classList.contains("hidden")) {
        detailBox.classList.add("hidden");
        details.textContent = "Details";
        return;
      }
      details.disabled = true;
      try {
        const data = await api(
          `/api/v1/missions/${encodeURIComponent(mission.mission_id)}/messages`
        );
        detailBox.textContent = (data.messages || [])
          .map((msg) => `${msg.sender || "?"} → ${msg.receiver || "?"}: ${msg.action || ""} ${msg.payload ? JSON.stringify(msg.payload) : ""}`)
          .join("\n") || "No audited messages for this mission.";
        detailBox.classList.remove("hidden");
        details.textContent = "Hide details";
      } catch (err) {
        detailBox.textContent = err.message;
        detailBox.classList.remove("hidden");
      } finally {
        details.disabled = false;
      }
    });
    actions.appendChild(details);
    if (actions.childNodes.length) node.appendChild(actions);
    node.appendChild(detailBox);
    return node;
  }

  // ------------------------------------------------------------ approvals

  const agencyBrandSelect = $("agency-brand-select");
  const agencyStatus = $("agency-status");

  function renderAgencyRows(target, rows, titleKey, detailKey, emptyText) {
    target.replaceChildren();
    if (!rows.length) {
      target.appendChild(emptyState(emptyText));
      return;
    }
    rows.forEach((row) => target.appendChild(moduleRow(
      row[titleKey] || "Untitled",
      row[detailKey] || "",
      String(row.status || "saved").replaceAll("_", " ").toUpperCase(),
    )));
  }

  async function refreshAgency() {
    agencyStatus.textContent = "Loading agency workspaces…";
    try {
      const brandData = await api("/api/agency/brands");
      const brands = brandData.brands || [];
      const current = agencyBrandSelect.value;
      agencyBrandSelect.replaceChildren();
      brands.forEach((brand) => {
        const option = document.createElement("option");
        option.value = brand.id;
        option.textContent = `${brand.name} · ${brand.kind}`;
        agencyBrandSelect.appendChild(option);
      });
      if (brands.some((brand) => brand.id === current)) agencyBrandSelect.value = current;
      const active = agencyBrandSelect.value;
      renderAgencyRows($("agency-brand-list"), brands, "name", "kind", "No brands yet.");
      const clearStudio = (message) => {
        ["agency-client-list", "agency-content-list", "agency-project-list", "agency-lead-list",
          "agency-campaign-list", "agency-competitor-list", "agency-contact-list",
          "agency-calendar-list", "agency-onboarding"].forEach((id) => {
          const node = $(id);
          if (node) renderAgencyRows(node, [], "name", "detail", message);
        });
      };
      if (!active) {
        clearStudio("Choose or create a brand first.");
        agencyStatus.textContent = "Create a brand workspace to begin.";
        return;
      }
      const now = new Date();
      const startsFrom = new Date(now.getTime() - 7 * 86400000).toISOString();
      const startsTo = new Date(now.getTime() + 30 * 86400000).toISOString();
      const settled = await Promise.allSettled([
        api(`/api/agency/clients?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/content/items?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/projects?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/leads?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/campaigns?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/competitors?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/contacts?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/calendar/slots?brand_id=${encodeURIComponent(active)}&starts_from=${encodeURIComponent(startsFrom)}&starts_to=${encodeURIComponent(startsTo)}`),
        api(`/api/agency/onboarding?brand_id=${encodeURIComponent(active)}`),
      ]);
      const value = (index, key) => (settled[index].status === "fulfilled" ? (settled[index].value[key] || []) : []);
      const err = (index) => (settled[index].status === "rejected" ? settled[index].reason.message : "");
      renderAgencyRows($("agency-client-list"), value(0, "clients"), "name", "website", err(0) || "No clients in this workspace yet.");
      renderAgencyRows($("agency-content-list"), value(1, "items"), "title", "body", err(1) || "No content drafts in this workspace yet.");
      renderAgencyRows($("agency-project-list"), value(2, "projects"), "name", "description", err(2) || "No projects yet.");
      renderAgencyRows($("agency-lead-list"), value(3, "leads"), "title", "source", err(3) || "No leads yet.");
      renderAgencyRows($("agency-campaign-list"), value(4, "campaigns"), "name", "objective", err(4) || "No campaigns yet.");
      renderAgencyRows($("agency-competitor-list"), value(5, "competitors"), "name", "website", err(5) || "No competitors yet.");
      renderAgencyRows($("agency-contact-list"), value(6, "contacts"), "name", "email", err(6) || "No contacts yet.");
      const slots = value(7, "slots");
      renderAgencyRows(
        $("agency-calendar-list"),
        slots.map((slot) => ({
          name: slot.title || slot.slot_id || "Slot",
          detail: `${(slot.starts_at || "").slice(0, 16).replace("T", " ")} · ${slot.status || "planned"}`,
          status: slot.status || "planned",
        })),
        "name",
        "detail",
        err(7) || "No calendar slots in the next month.",
      );
      const onboardingNode = $("agency-onboarding");
      if (onboardingNode) {
        onboardingNode.replaceChildren();
        if (settled[8].status !== "fulfilled") {
          onboardingNode.appendChild(emptyState(err(8) || "Onboarding unavailable."));
        } else {
          const report = settled[8].value.onboarding || {};
          const lines = Object.entries(report).slice(0, 12).map(([key, val]) => ({
            name: key,
            detail: typeof val === "object" ? JSON.stringify(val) : String(val),
            status: "info",
          }));
          renderAgencyRows(onboardingNode, lines, "name", "detail", "No onboarding report fields.");
        }
      }
      if ($("agency-studio-limits")) {
        $("agency-studio-limits").textContent =
          "List endpoints for estimates, KPIs, and deliverables are not exposed yet. Create-only APIs exist; this panel stays honest instead of inventing rows.";
      }
      const failed = settled.filter((item) => item.status === "rejected").length;
      agencyStatus.textContent = failed
        ? `Loaded studio panels with ${failed} unavailable endpoint${failed === 1 ? "" : "s"}.`
        : `Loaded studio for ${brands.length} brand${brands.length === 1 ? "" : "s"}.`;
    } catch (error) {
      agencyStatus.textContent = `Agency workspace unavailable: ${error.message}`;
    }
  }

  $("agency-refresh").addEventListener("click", refreshAgency);
  document.querySelectorAll('[data-page-target="agency"], [data-go-page="agency"]').forEach((node) => {
    node.addEventListener("click", refreshAgency);
  });
  agencyBrandSelect.addEventListener("change", refreshAgency);
  $("agency-brand-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const brandName = $("agency-brand-name").value.trim();
    if (!brandName) {
      agencyStatus.textContent = "Enter a brand name before creating a workspace.";
      return;
    }
    try {
      await api("/api/agency/brands", { method: "POST", body: {
        name: brandName, kind: $("agency-brand-kind").value,
      } });
      $("agency-brand-name").value = "";
      agencyStatus.textContent = "Brand workspace created.";
      await refreshAgency();
    } catch (error) { agencyStatus.textContent = error.message; }
  });
  $("agency-client-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!agencyBrandSelect.value) { agencyStatus.textContent = "Create or select a brand first."; return; }
    try {
      await api("/api/agency/clients", { method: "POST", body: {
        brand_id: agencyBrandSelect.value,
        name: $("agency-client-name").value.trim(),
        website: $("agency-client-website").value.trim(),
      } });
      $("agency-client-form").reset();
      agencyStatus.textContent = "Client record saved.";
      await refreshAgency();
    } catch (error) { agencyStatus.textContent = error.message; }
  });
  $("agency-content-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!agencyBrandSelect.value) { agencyStatus.textContent = "Create or select a brand first."; return; }
    try {
      await api("/api/agency/content/items", { method: "POST", body: {
        brand_id: agencyBrandSelect.value,
        title: $("agency-content-title").value.trim(),
        author: "Owner",
        body: $("agency-content-body").value,
      } });
      $("agency-content-form").reset();
      agencyStatus.textContent = "Content draft saved. It has not been sent or published.";
      await refreshAgency();
    } catch (error) { agencyStatus.textContent = error.message; }
  });

  async function agencyCreate(path, body, formId, okMessage) {
    if (!agencyBrandSelect.value) { agencyStatus.textContent = "Create or select a brand first."; return; }
    try {
      await api(path, { method: "POST", body: { brand_id: agencyBrandSelect.value, ...body } });
      if (formId) $(formId)?.reset();
      agencyStatus.textContent = okMessage;
      await refreshAgency();
    } catch (error) { agencyStatus.textContent = error.message; }
  }

  $("agency-project-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await agencyCreate("/api/agency/projects", {
      name: $("agency-project-name").value.trim(),
      description: $("agency-project-desc").value.trim(),
    }, "agency-project-form", "Project saved.");
  });
  $("agency-lead-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await agencyCreate("/api/agency/leads", {
      title: $("agency-lead-title").value.trim(),
      source: $("agency-lead-source").value.trim(),
    }, "agency-lead-form", "Lead saved.");
  });
  $("agency-campaign-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await agencyCreate("/api/agency/campaigns", {
      name: $("agency-campaign-name").value.trim(),
      objective: $("agency-campaign-objective").value.trim(),
    }, "agency-campaign-form", "Campaign saved.");
  });
  $("agency-competitor-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await agencyCreate("/api/agency/competitors", {
      name: $("agency-competitor-name").value.trim(),
      website: $("agency-competitor-website").value.trim(),
    }, "agency-competitor-form", "Competitor saved.");
  });
  $("agency-contact-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await agencyCreate("/api/agency/contacts", {
      name: $("agency-contact-name").value.trim(),
      email: $("agency-contact-email").value.trim(),
    }, "agency-contact-form", "Contact saved.");
  });

  async function refreshApprovals() {
    try {
      const data = await api("/api/v1/approvals");
      el.approvalList.innerHTML = "";
      const badge = $("approval-nav-count");
      badge.textContent = data.count ? String(data.count) : "";
      if (!data.count) {
        el.approvalList.innerHTML = '<div class="empty-state">No actions are waiting for approval.</div>';
        el.approvals.classList.remove("hidden");
        return;
      }
      data.approvals.forEach((approval) => {
        const node = document.createElement("div");
        node.className = "approval";
        node.innerHTML =
          `<div><strong>${escapeHtml(approval.agent_id)}</strong> wants to run ` +
          `<strong>${escapeHtml(approval.tool_name)}</strong></div>` +
          `<code>${escapeHtml(JSON.stringify(approval.tool_arguments, null, 2))}</code>`;

        const actions = document.createElement("div");
        actions.className = "approval-actions";
        [["Approve", true, "btn-approve"], ["Deny", false, "btn-deny"]].forEach(
          ([label, approve, cls]) => {
            const btn = document.createElement("button");
            btn.className = cls;
            btn.textContent = label;
            btn.addEventListener("click", async () => {
              actions.querySelectorAll("button").forEach((b) => (b.disabled = true));
              try {
                await api(`/api/v1/approvals/${encodeURIComponent(approval.approval_id)}`, {
                  method: "POST", body: { approve },
                });
                pushLog("approval", `${approval.tool_name} ${approve ? "approved" : "denied"}`);
                refreshApprovals();
              } catch (err) {
                actions.querySelectorAll("button").forEach((b) => (b.disabled = false));
                pushLog("error", err.message);
                el.approvalList.insertAdjacentHTML(
                  "afterbegin",
                  `<div class="empty-state">${escapeHtml(err.message)}</div>`,
                );
              }
            });
            actions.appendChild(btn);
          }
        );
        node.appendChild(actions);
        el.approvalList.appendChild(node);
      });
      el.approvals.classList.remove("hidden");
    } catch (err) {
      pushLog("error", `Could not load approvals: ${err.message}`);
      el.approvalList.innerHTML =
        `<div class="empty-state">Could not load approvals: ${escapeHtml(err.message)}</div>`;
      el.approvals.classList.remove("hidden");
    }
  }

  // ----------------------------------------------------- system workspaces
  function moduleRow(title, detail, status, tone = "") {
    const row = document.createElement("article");
    row.className = "module-row";
    const copy = document.createElement("div");
    copy.className = "module-row-copy";
    const strong = document.createElement("strong");
    strong.textContent = title;
    const small = document.createElement("small");
    small.textContent = detail;
    copy.append(strong, small);
    const badge = document.createElement("span");
    badge.className = `row-status ${tone}`.trim();
    badge.textContent = status;
    row.append(copy, badge);
    return row;
  }

  function emptyState(message) {
    const node = document.createElement("div");
    node.className = "empty-state";
    node.textContent = message;
    return node;
  }

  async function refreshFleet() {
    const list = $("fleet-list");
    try {
      const data = await api("/api/v1/nodes");
      list.innerHTML = "";
      if (!data.nodes.length) list.appendChild(emptyState("No worker nodes enrolled yet. Jarvis is running on this host."));
      (data.nodes || []).forEach((node) => {
        const capabilities = (node.capabilities || []).join(" · ") || "No capabilities reported";
        const trust = node.untrusted_ok ? "sandbox enabled" : "sandbox not enabled";
        const row = moduleRow(
          node.name || node.node_id,
          `${node.platform || "unknown"} · ${capabilities} · ${trust}`,
          node.connected ? "ONLINE" : "OFFLINE",
          node.connected ? "" : "offline",
        );
        const actions = document.createElement("div");
        actions.className = "fleet-actions";
        const trustBtn = document.createElement("button");
        trustBtn.type = "button";
        trustBtn.className = "ghost";
        trustBtn.textContent = node.untrusted_ok ? "Revoke trust" : "Trust sandbox";
        trustBtn.addEventListener("click", async (event) => {
          event.stopPropagation();
          const next = !node.untrusted_ok;
          const confirmMsg = next
            ? `Allow ${node.name || node.node_id} to run untrusted model-generated code?`
            : `Remove untrusted-code trust from ${node.name || node.node_id}?`;
          if (!window.confirm(confirmMsg)) return;
          try {
            await api(`/api/v1/nodes/${encodeURIComponent(node.node_id)}/trust`, {
              method: "POST",
              body: { untrusted_ok: next },
            });
            refreshFleet();
          } catch (err) {
            pushLog("error", err.message);
            window.alert(err.message);
          }
        });
        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.className = "ghost danger";
        deleteBtn.textContent = "Delete";
        deleteBtn.addEventListener("click", async (event) => {
          event.stopPropagation();
          if (!window.confirm(`Delete node ${node.name || node.node_id}? Its secret stops working immediately.`)) return;
          try {
            await api(`/api/v1/nodes/${encodeURIComponent(node.node_id)}`, { method: "DELETE" });
            refreshFleet();
          } catch (err) {
            pushLog("error", err.message);
            window.alert(err.message);
          }
        });
        actions.append(trustBtn, deleteBtn);
        row.appendChild(actions);
        list.appendChild(row);
      });
    } catch (err) { list.replaceChildren(emptyState(`Node registry unavailable: ${err.message}`)); }
  }

  async function refreshDevices() {
    const list = $("device-list");
    try {
      const data = await api("/api/v1/devices");
      list.innerHTML = "";
      if (!data.devices.length) list.appendChild(emptyState("No iOS or Shortcut reports received yet."));
      (data.devices || []).forEach((device) => {
        const metrics = device.metrics && typeof device.metrics === "object"
          ? Object.entries(device.metrics).slice(0, 3).map(([k, v]) => `${k}: ${v}`).join(" · ") : "";
        list.appendChild(moduleRow(device.name || device.device_id, [device.platform, device.model, device.via, metrics].filter(Boolean).join(" · "), (device.created_at || "Reported").slice(0, 16).replace("T", " "), ""));
      });
    } catch (err) { list.replaceChildren(emptyState(`Device reports unavailable: ${err.message}`)); }
  }

  async function refreshAdapters() {
    const list = $("adapter-list");
    try {
      const data = await api("/api/v1/adapters/health");
      list.innerHTML = "";
      if (!data.adapters?.length) list.appendChild(emptyState("No external data adapters are registered in this build."));
      (data.adapters || []).forEach((adapter) => {
        const tone = adapter.circuit === "open" || adapter.last_outcome === "unavailable" ? "offline"
          : adapter.last_outcome === "stale" || adapter.last_outcome === "invalid" ? "warn" : "";
        list.appendChild(moduleRow(adapter.name, `Circuit ${adapter.circuit} · last result ${adapter.last_outcome || "none"}`, (adapter.last_outcome || "READY").toUpperCase(), tone));
      });
    } catch (err) { list.replaceChildren(emptyState(`Adapter health unavailable: ${err.message}`)); }
  }

  async function refreshAgents() {
    const list = $("agent-list");
    try {
      const data = await api("/api/v1/agents");
      list.innerHTML = "";
      (data.agents || []).forEach((agent) => list.appendChild(moduleRow(agent.name || agent.id, `${agent.model_preference || "fast"} model · ${(agent.tools || []).length} tools · ${(agent.capabilities || []).join(", ") || "no capabilities"}`, (agent.id || "AGENT").toUpperCase())));
    } catch (err) { list.replaceChildren(emptyState(`Agent registry unavailable: ${err.message}`)); }
  }

  async function refreshTools() {
    const list = $("tool-list");
    try {
      const data = await api("/api/v1/tools");
      list.innerHTML = "";
      (data.tools || []).forEach((tool) => list.appendChild(moduleRow(tool.name, `${tool.capability} · ${tool.description}`, tool.risk, tool.risk === "DANGEROUS" ? "warn" : "")));
    } catch (err) { list.replaceChildren(emptyState(`Tool registry unavailable: ${err.message}`)); }
  }

  async function refreshSkillRequests() {
    const list = $("skill-request-list");
    if (!list) return;
    try {
      const data = await api("/api/v1/skill-requests");
      const rows = data.requests || [];
      list.replaceChildren();
      if (!rows.length) {
        list.appendChild(emptyState("No skill gaps filed yet. Chat records them when a capability is missing."));
        return;
      }
      rows.forEach((request) => {
        const row = moduleRow(
          request.skill || request.request_id,
          `${request.need || request.reason || "No detail"} · hit ${request.times_hit || 1}×`,
          String(request.status || "open").toUpperCase(),
          request.status === "open" ? "warn" : "",
        );
        const actions = document.createElement("div");
        actions.className = "fleet-actions";
        ["planned", "done", "dismissed", "open"].forEach((status) => {
          if (status === request.status) return;
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "ghost";
          btn.textContent = status;
          btn.addEventListener("click", async () => {
            try {
              await api(`/api/v1/skill-requests/${encodeURIComponent(request.request_id)}`, {
                method: "PATCH",
                body: { status },
              });
              refreshSkillRequests();
            } catch (err) {
              pushLog("error", err.message);
              window.alert(err.message);
            }
          });
          actions.appendChild(btn);
        });
        row.appendChild(actions);
        list.appendChild(row);
      });
    } catch (err) {
      list.replaceChildren(emptyState(`Skill requests unavailable: ${err.message}`));
    }
  }

  document.querySelectorAll("[data-module-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("[data-module-tab]").forEach((item) => item.classList.toggle("active", item === tab));
      const which = tab.dataset.moduleTab;
      $("agent-list").classList.toggle("hidden", which !== "agents");
      $("tool-list").classList.toggle("hidden", which !== "tools");
      const skills = $("skill-request-list");
      if (skills) skills.classList.toggle("hidden", which !== "skills");
      if (which === "skills") refreshSkillRequests();
    });
  });

  $("enroll-node").addEventListener("click", async () => {
    const button = $("enroll-node");
    const result = $("enroll-result");
    button.disabled = true;
    try {
      const data = await api("/api/v1/nodes/enrol", { method: "POST", body: { label: "Jarvis worker" } });
      result.textContent = `One-time token (expires in ${data.expires_in_minutes} minutes):\n${data.enrolment_token}\n${data.note}`;
      result.classList.remove("hidden");
    } catch (err) { result.textContent = `Enrollment failed: ${err.message}`; result.classList.remove("hidden"); }
    finally { button.disabled = false; }
  });

  async function refreshUsage() {
    const summary = $("usage-summary");
    try {
      const [usage, stats] = await Promise.all([api("/api/usage"), api("/api/v1/telemetry/stats")]);
      summary.innerHTML = "";
      const grid = document.createElement("div");
      grid.className = "usage-metrics";
      [["CALLS TODAY", usage.today_totals.calls], ["TOKENS TODAY", (usage.today_totals.prompt_tokens + usage.today_totals.completion_tokens).toLocaleString()], ["EST. COST", `$${usage.today_totals.cost_usd}`], ["FEEDBACK", stats.training_examples_ready]].forEach(([label, value]) => {
        const tile = document.createElement("article"); tile.className = "usage-metric";
        const name = document.createElement("small"); name.textContent = label;
        const number = document.createElement("strong"); number.textContent = value;
        tile.append(name, number); grid.appendChild(tile);
      });
      summary.appendChild(grid);
      const breakdown = document.createElement("div"); breakdown.className = "usage-breakdown";
      const providers = new Map();
      (usage.calls || []).forEach((call) => providers.set(call.provider, (providers.get(call.provider) || 0) + 1));
      breakdown.textContent = providers.size ? `Recent providers · ${[...providers].map(([name, count]) => `${name} (${count})`).join(" · ")}` : "No model calls recorded yet.";
      summary.appendChild(breakdown);
      $("usage-caption").textContent = `Today · UTC ${usage.today} · budgets: ${usage.budgets.day_usd} USD / day`;
    } catch (err) { summary.replaceChildren(emptyState(`Usage ledger unavailable: ${err.message}`)); }
  }
  $("usage-refresh").addEventListener("click", refreshUsage);

  async function refreshProviderStatus() {
    try {
      const response = await fetch("/health");
      if (!response.ok) throw new Error(`Health check failed (${response.status})`);
      const health = await response.json();
      const engines = health.engines || {};
      const active = (engines.available || []).filter((provider) => provider !== "echo");
      $("provider-live-status").textContent = active.length ? `${active.length} ENGINE${active.length > 1 ? "S" : ""} WIRED` : "ECHO FALLBACK";
      const runtime = $("provider-runtime");
      runtime.replaceChildren();
      const pip = document.createElement("span"); pip.className = "status-pip";
      const text = document.createElement("span"); text.textContent = active.length ? `Jarvis can currently route to ${active.join(" + ")}.` : "No compatible model endpoint is active yet. Save Groq/Gemini or an OpenAI-compatible endpoint and model.";
      runtime.append(pip, text);
    } catch (err) {
      pushLog("error", `Provider health unavailable: ${err.message}`);
      $("provider-live-status").textContent = "STATUS UNAVAILABLE";
    }
    await loadProviderKeys();
  }

  const providerPreset = $("provider-preset");
  const providerProtocol = $("provider-protocol");
  const providerEndpoint = $("provider-endpoint");
  const providerModel = $("provider-model");
  const providerKeyInput = $("provider-new-key");
  const providerShowPlain = $("provider-show-plain");
  const providerShowAdvanced = $("provider-show-advanced");
  const PROVIDER_DEFAULTS = {
    groq: { protocol: "openai", endpoint: "https://api.groq.com/openai/v1", model: "openai/gpt-oss-120b" },
    gemini: { protocol: "gemini", endpoint: "", model: "gemini-2.5-flash" },
    openrouter: { protocol: "openai", endpoint: "https://openrouter.ai/api/v1", model: "openai/gpt-oss-120b" },
    openai: { protocol: "openai", endpoint: "https://api.openai.com/v1", model: "gpt-4o-mini" },
    ollama: { protocol: "openai", endpoint: "http://127.0.0.1:11434/v1", model: "qwen3:14b", needsInput: true },
    anthropic: { protocol: "anthropic", endpoint: "https://api.anthropic.com/v1", model: "claude-3-5-sonnet-latest" },
    deepseek: { protocol: "openai", endpoint: "https://api.deepseek.com/v1", model: "deepseek-chat" },
    mistral: { protocol: "openai", endpoint: "https://api.mistral.ai/v1", model: "mistral-small-latest" },
    cerebras: { protocol: "openai", endpoint: "https://api.cerebras.ai/v1", model: "llama-3.3-70b" },
    together: { protocol: "openai", endpoint: "https://api.together.xyz/v1", model: "meta-llama/Llama-3.3-70B-Instruct-Turbo" },
    fireworks: { protocol: "openai", endpoint: "https://api.fireworks.ai/inference/v1", model: "accounts/fireworks/models/llama-v3p3-70b-instruct" },
    cohere: { protocol: "openai", endpoint: "https://api.cohere.ai/compatibility/v1", model: "command-r-plus" },
    nvidia: { protocol: "openai", endpoint: "https://integrate.api.nvidia.com/v1", model: "meta/llama-3.3-70b-instruct" },
    cloudflare: { protocol: "openai", endpoint: "", model: "@cf/meta/llama-3.3-70b-instruct-fp8-fast", needsInput: true },
    "github-models": { protocol: "openai", endpoint: "https://models.inference.ai.azure.com", model: "gpt-4o-mini" },
    huggingface: { protocol: "openai", endpoint: "https://router.huggingface.co/v1", model: "Qwen/Qwen2.5-72B-Instruct" },
    kaggle: { protocol: "kaggle", endpoint: "", model: "" },
    custom: { protocol: "custom", endpoint: "", model: "", needsInput: true },
  };
  function updateProviderFieldVisibility() {
    const value = providerPreset.value;
    const preset = PROVIDER_DEFAULTS[value];
    const showExtra = providerShowAdvanced.checked || value === "custom" || Boolean(preset && preset.needsInput) || !preset;
    $("provider-custom-name-wrap").classList.toggle("hidden", value !== "custom");
    $("provider-protocol-wrap").classList.toggle("hidden", !showExtra);
    $("provider-model-wrap").classList.toggle("hidden", !showExtra);
    $("provider-endpoint-wrap").classList.toggle("hidden", !showExtra);
  }
  function syncProviderPreset(prefill = true) {
    const value = providerPreset.value;
    const preset = PROVIDER_DEFAULTS[value];
    if (preset) {
      providerProtocol.value = preset.protocol;
      if (prefill) {
        providerEndpoint.value = preset.endpoint;
        providerModel.value = preset.model;
      }
    } else {
      providerProtocol.value = value === "custom" ? "custom" : "openai";
    }
    updateProviderFieldVisibility();
  }
  providerPreset.addEventListener("change", () => syncProviderPreset(true));
  providerShowAdvanced.addEventListener("change", updateProviderFieldVisibility);
  syncProviderPreset(true);
  providerShowPlain.addEventListener("change", () => {
    providerKeyInput.type = providerShowPlain.checked ? "text" : "password";
  });

  function providerSlug(value) {
    return value.toLowerCase().trim().replace(/[^a-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);
  }

  async function revealProvider(provider) {
    const data = await api("/api/v1/settings/providers/reveal", { method: "POST", body: { provider } });
    return data.api_key || "";
  }

  async function loadProviderKeys() {
    const list = $("provider-key-list");
    try {
      const data = await api("/api/v1/settings/providers");
      const rows = Object.values(data.providers || {});
      const existingOptions = new Set([...providerPreset.options].map((option) => option.value));
      rows.forEach((item) => {
        if (!existingOptions.has(item.provider)) {
          const option = document.createElement("option"); option.value = item.provider;
          option.textContent = `${item.name} (saved)`; option.dataset.dynamic = "true"; providerPreset.appendChild(option);
        }
      });
      list.replaceChildren();
      if (!rows.length) { list.appendChild(emptyState("No provider keys saved yet.")); return; }
      rows.forEach((item) => {
        const card = document.createElement("article"); card.className = "provider-key-item";
        const info = document.createElement("div"); info.className = "provider-key-info";
        const title = document.createElement("strong"); title.textContent = item.name;
        const meta = document.createElement("small");
        const routable = ["groq", "gemini"].includes(item.provider) || (item.protocol === "openai" && item.endpoint && item.model);
        meta.textContent = `${item.configured ? item.masked : "No key"} · ${item.source === "environment" ? "environment" : "encrypted on host"} · ${routable ? "routing ready" : "key saved; adapter details needed"}${item.model ? ` · ${item.model}` : ""}`;
        info.append(title, meta);
        const toggleLabel = document.createElement("label"); toggleLabel.className = "provider-toggle";
        const toggle = document.createElement("input"); toggle.type = "checkbox"; toggle.checked = !!item.enabled; toggle.disabled = !item.configured;
        toggle.addEventListener("change", async () => {
          try { await api("/api/v1/settings/providers", { method: "PATCH", body: { provider: item.provider, enabled: toggle.checked } }); await loadProviderKeys(); }
          catch (err) { toggle.checked = !toggle.checked; window.alert(err.message); }
        });
        const toggleText = document.createElement("span"); toggleText.textContent = item.enabled ? "Enabled" : "Disabled";
        toggleLabel.append(toggle, toggleText);
        const actions = document.createElement("div"); actions.className = "provider-key-actions";
        const makeButton = (label, handler, danger = false) => { const b = document.createElement("button"); b.type = "button"; b.className = danger ? "ghost danger" : "ghost"; b.textContent = label; b.addEventListener("click", handler); return b; };
        const setProviderStatus = (message, color = "") => {
          $("provider-form-status").style.color = color;
          $("provider-form-status").textContent = message;
        };
        // View / Copy / Clear only make sense when a key is actually stored.
        if (item.configured) {
          actions.append(
            makeButton("View", async () => {
              try {
                const key = await revealProvider(item.provider);
                providerPreset.value = item.provider;
                syncProviderPreset(false);
                providerProtocol.value = item.protocol || providerProtocol.value;
                providerEndpoint.value = item.endpoint || "";
                providerModel.value = item.model || "";
                if (item.provider === "custom" || ![...providerPreset.options].some((o) => !o.dataset.dynamic && o.value === item.provider)) {
                  $("provider-custom-name").value = item.name || "";
                }
                providerKeyInput.value = key;
                providerKeyInput.type = "text";
                providerShowPlain.checked = true;
                updateProviderFieldVisibility();
                setProviderStatus("Key revealed in the editor. Hide it when finished.");
              } catch (err) { window.alert(err.message); }
            }),
            makeButton("Copy", async () => {
              try {
                const key = await revealProvider(item.provider);
                await navigator.clipboard.writeText(key);
                setProviderStatus(`${item.name} key copied to clipboard.`);
              } catch (_) {
                setProviderStatus("Clipboard access failed. Use View, then copy the key.");
              }
            }),
            makeButton("Clear", async () => {
              if (!window.confirm(`Clear the ${item.name} key?`)) return;
              try {
                await api(`/api/v1/settings/providers/${encodeURIComponent(item.provider)}`, { method: "DELETE" });
                setProviderStatus(`${item.name} key cleared.`);
                await loadProviderKeys();
              } catch (err) { window.alert(err.message); }
            }, true),
          );
        }
        card.append(info, toggleLabel, actions); list.appendChild(card);
      });
    } catch (err) { list.replaceChildren(emptyState(`Could not load provider keys: ${err.message}`)); }
  }

  $("provider-test").addEventListener("click", async () => {
    const preset = providerPreset.value;
    const name = preset === "custom" ? $("provider-custom-name").value.trim() : providerPreset.selectedOptions[0].textContent;
    const provider = preset === "custom" ? providerSlug(name) : preset;
    if (!provider || !providerKeyInput.value.trim()) {
      $("provider-form-status").style.color = "";
      $("provider-form-status").textContent = "Enter an API key before testing.";
      return;
    }
    const button = $("provider-test"); button.disabled = true; button.textContent = "Testing…";
    try {
      const result = await api("/api/v1/settings/providers/test", { method: "POST", body: {
        provider, name, api_key: providerKeyInput.value, endpoint: $("provider-endpoint").value.trim(),
        model: $("provider-model").value.trim(), protocol: providerProtocol.value,
      }});
      $("provider-form-status").textContent = result.message;
      $("provider-form-status").style.color = result.ok ? "var(--good)" : "var(--warn)";
    } catch (err) {
      $("provider-form-status").style.color = "";
      $("provider-form-status").textContent = err.message;
    }
    finally { button.disabled = false; button.textContent = "Test key"; }
  });

  $("provider-key-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const preset = providerPreset.value;
    const name = preset === "custom" ? $("provider-custom-name").value.trim() : providerPreset.selectedOptions[0].textContent;
    const provider = preset === "custom" ? providerSlug(name) : preset;
    if (!provider || !providerKeyInput.value.trim()) {
      $("provider-form-status").style.color = "";
      $("provider-form-status").textContent = "Choose a provider and enter its API key.";
      return;
    }
    const button = event.submitter || $("provider-key-form").querySelector("button[type=submit]"); button.disabled = true; button.textContent = "Saving…";
    try {
      await api("/api/v1/settings/providers", { method: "PUT", body: {
        provider, name, api_key: providerKeyInput.value, endpoint: $("provider-endpoint").value.trim(),
        model: $("provider-model").value.trim(), protocol: providerProtocol.value,
      }});
      providerKeyInput.value = "";
      $("provider-form-status").style.color = "";
      $("provider-form-status").textContent = `${name} saved.`;
      await loadProviderKeys();
    } catch (err) {
      $("provider-form-status").style.color = "";
      $("provider-form-status").textContent = err.message;
    }
    finally { button.disabled = false; button.textContent = "Save provider"; }
  });

  const SETUP_KEY = "jarvis.setup.checklist";
  function updateSetupProgress() {
    const checks = [...document.querySelectorAll("[data-setup-check]")];
    const completed = checks.filter((check) => check.checked).length;
    $("setup-progress-label").textContent = `${completed} of ${checks.length} reviewed on this browser`;
    $("setup-progress-fill").style.width = `${checks.length ? completed / checks.length * 100 : 0}%`;
    checks.forEach((check) => {
      const step = check.closest(".setup-step");
      step.classList.toggle("complete", check.checked);
      step.querySelector(".step-state").textContent = check.checked ? "COMPLETE" : step.querySelector(".step-number").textContent === "04" || step.querySelector(".step-number").textContent === "05" ? "OPTIONAL" : "TO DO";
    });
    localStorage.setItem(SETUP_KEY, JSON.stringify(Object.fromEntries(checks.map((check) => [check.dataset.setupCheck, check.checked]))));
  }
  try {
    const saved = JSON.parse(localStorage.getItem(SETUP_KEY) || "{}");
    document.querySelectorAll("[data-setup-check]").forEach((check) => { check.checked = Boolean(saved[check.dataset.setupCheck]); check.addEventListener("change", updateSetupProgress); });
  } catch (_) { /* a malformed local checklist starts fresh */ }
  updateSetupProgress();
  $("setup-reset").addEventListener("click", () => {
    document.querySelectorAll("[data-setup-check]").forEach((check) => { check.checked = false; });
    updateSetupProgress();
  });

  // --------------------------------------------------------------- todos
  const TODO_TRACKS = ["jarvis", "job_switch", "saloni", "crypto", "docs_tool", "content", "personal"];
  let todoFilterTrack = "";

  function renderTodoTrackSwitcher(summary) {
    if (!el.todoTracks) return;
    const tracks = summary.tracks || TODO_TRACKS.map((track) => ({ track, is_active: false, open: 0 }));
    el.todoTracks.replaceChildren();
    tracks.forEach((entry) => {
      const name = entry.track;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `scope-chip${entry.is_active ? " active" : ""}`;
      btn.textContent = `${name}${entry.open ? ` (${entry.open})` : ""}`;
      btn.title = entry.is_active ? `Park ${name}` : `Activate ${name}`;
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        try {
          await api(`/api/v1/todos/tracks/${encodeURIComponent(name)}`, {
            method: "POST",
            body: { is_active: !entry.is_active },
          });
          loadTodos();
        } catch (err) {
          pushLog("error", err.message);
          el.todoVerdict.textContent = err.message;
        } finally {
          btn.disabled = false;
        }
      });
      el.todoTracks.appendChild(btn);
    });
  }

  function renderTodoFilters(summary) {
    if (!el.todoFilters) return;
    const tracks = (summary.tracks || []).map((entry) => entry.track);
    const names = tracks.length ? tracks : TODO_TRACKS;
    el.todoFilters.replaceChildren();
    [{ id: "", label: "active tracks" }, ...names.map((track) => ({ id: track, label: track }))].forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `scope-chip${todoFilterTrack === item.id ? " active" : ""}`;
      btn.textContent = item.label;
      btn.addEventListener("click", () => {
        todoFilterTrack = item.id;
        loadTodos();
      });
      el.todoFilters.appendChild(btn);
    });
  }

  async function loadTodos() {
    try {
      const listPath = todoFilterTrack
        ? `/api/v1/todos?track=${encodeURIComponent(todoFilterTrack)}`
        : "/api/v1/todos?active_only=true";
      const [summary, nextData, listData] = await Promise.all([
        api("/api/v1/todos/summary"),
        api("/api/v1/todos/next"),
        api(listPath),
      ]);
      el.todoVerdict.textContent = summary.verdict || "";
      renderTodoTrackSwitcher(summary);
      renderTodoFilters(summary);
      if (nextData.todo) {
        const t = nextData.todo;
        el.todoNext.classList.remove("hidden");
        el.todoNext.innerHTML =
          `<strong>${escapeHtml(t.title)}</strong>` +
          `<span class="hint"> · ${escapeHtml(t.track)} · P${escapeHtml(String(t.priority))} · ${escapeHtml(t.status)}</span>`;
      } else {
        el.todoNext.classList.add("hidden");
      }
      el.todoList.innerHTML = "";
      const rows = listData.todos || [];
      if (!rows.length) {
        el.todoList.appendChild(emptyState(todoFilterTrack
          ? `No todos on ${todoFilterTrack}.`
          : "No open todos on active tracks."));
        return;
      }
      rows.slice(0, 40).forEach((todo) => {
        const row = document.createElement("div");
        row.className = "todo-row";
        const due = todo.due_at ? ` · due ${(todo.due_at || "").slice(0, 16).replace("T", " ")}` : "";
        row.innerHTML =
          `<span>${escapeHtml(todo.title)}</span>` +
          `<span class="hint">${escapeHtml(todo.track)} · P${escapeHtml(String(todo.priority))}${escapeHtml(due)}</span>`;
        const done = document.createElement("button");
        done.type = "button";
        done.className = "ghost";
        done.textContent = "Done";
        done.addEventListener("click", async () => {
          try {
            await api(`/api/v1/todos/${encodeURIComponent(todo.todo_id)}`, {
              method: "PATCH",
              body: { status: "done" },
            });
            loadTodos();
          } catch (err) {
            pushLog("error", `Could not mark todo done: ${err.message}`);
            el.todoVerdict.textContent = `Could not mark done: ${err.message}`;
          }
        });
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "ghost danger";
        remove.textContent = "Delete";
        remove.addEventListener("click", async () => {
          if (!window.confirm(`Delete "${todo.title}"?`)) return;
          try {
            await api(`/api/v1/todos/${encodeURIComponent(todo.todo_id)}`, { method: "DELETE" });
            loadTodos();
          } catch (err) {
            pushLog("error", `Could not delete todo: ${err.message}`);
            el.todoVerdict.textContent = `Could not delete: ${err.message}`;
          }
        });
        row.append(done, remove);
        el.todoList.appendChild(row);
      });
    } catch (err) {
      pushLog("error", `Todos load failed: ${err.message}`);
    }
  }

  el.todoAddForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const title = el.todoTitle.value.trim();
    if (!title) return;
    const track = (el.todoTrack?.value || "jarvis").trim();
    const priority = Number(el.todoPriority?.value || 2);
    const due_at = el.todoDue?.value ? el.todoDue.value : null;
    try {
      await api("/api/v1/todos", {
        method: "POST",
        body: { title, track, priority, due_at },
      });
      el.todoTitle.value = "";
      if (el.todoDue) el.todoDue.value = "";
      if (el.todoPriority) el.todoPriority.value = "2";
      loadTodos();
    } catch (err) {
      pushLog("error", err.message);
      el.todoVerdict.textContent = err.message;
    }
  });

  // --------------------------------------------------------------- memory

  const SCOPES = ["all", "user", "project", "mission"];
  let memoryScope = "all";
  let memoryQuery = "";

  function setMemoryScope(scope, { reload = true } = {}) {
    memoryScope = SCOPES.includes(scope) ? scope : "all";
    if (el.memoryScopeSelect) el.memoryScopeSelect.value = memoryScope;
    renderScopeChips();
    if (reload) loadMemory();
  }

  function renderScopeChips() {
    el.memoryScopes.innerHTML = "";
    SCOPES.forEach((scope) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `scope-chip${scope === memoryScope ? " active" : ""}`;
      btn.textContent = scope;
      btn.addEventListener("click", () => setMemoryScope(scope));
      el.memoryScopes.appendChild(btn);
    });
  }

  async function loadMemory() {
    const scopeParam = memoryScope === "all" ? "" : `scope=${encodeURIComponent(memoryScope)}`;
    try {
      let entries;
      if (memoryQuery) {
        const params = new URLSearchParams({ q: memoryQuery });
        // "all" is an explicit owner browse. An omitted scope is not every mission.
        params.set("scope", memoryScope === "all" ? "all" : memoryScope);
        const found = await api(`/api/v1/memory/search?${params}`);
        entries = found.results;
        // Say plainly when semantic matching was unavailable, so a thin result
        // set isn't mistaken for an empty memory.
        el.memoryMethod.textContent = found.semantic
          ? `${entries.length} match(es) — semantic + keyword`
          : `${entries.length} match(es) — keyword only (semantic search unavailable)`;
        el.memoryMethod.classList.remove("hidden");
      } else {
        const listing = await api(`/api/v1/memory${scopeParam ? "?" + scopeParam : ""}`);
        entries = listing.entries;
        el.memoryMethod.classList.add("hidden");
      }
      renderMemory(entries);
      loadDatasets();
      loadCandidates();
      loadEpisodes();
      loadBriefing();
    } catch (err) {
      pushLog("error", `Memory load failed: ${err.message}`);
    }
  }

  async function loadCandidates() {
    if (!el.candidateList) return;
    try {
      const data = await api("/api/v1/memory/candidates");
      const rows = data.candidates || [];
      el.candidateList.replaceChildren();
      if (!rows.length) {
        el.candidateList.appendChild(emptyState("No open memory candidates."));
        return;
      }
      rows.forEach((candidate) => {
        const card = document.createElement("article");
        card.className = "module-row brain-candidate";
        const copy = document.createElement("div");
        copy.className = "row-copy";
        const title = document.createElement("strong");
        title.textContent = candidate.mem_key || candidate.candidate_id;
        const detail = document.createElement("small");
        detail.textContent = `${candidate.value || ""} · ${candidate.candidate_type || "note"} · ${candidate.sensitivity || "normal"}`;
        copy.append(title, detail);
        const actions = document.createElement("div");
        actions.className = "brain-actions";
        const accept = document.createElement("button");
        accept.type = "button";
        accept.className = "ghost";
        accept.textContent = "Accept";
        accept.addEventListener("click", async () => {
          try {
            await api(`/api/v1/memory/candidates/${encodeURIComponent(candidate.candidate_id)}/accept`, { method: "POST", body: {} });
            loadMemory();
          } catch (err) { pushLog("error", err.message); }
        });
        const correct = document.createElement("button");
        correct.type = "button";
        correct.className = "ghost";
        correct.textContent = "Correct";
        correct.addEventListener("click", async () => {
          const next = window.prompt("Corrected value", candidate.value || "");
          if (next === null) return;
          const value = next.trim();
          if (!value) return;
          try {
            await api(`/api/v1/memory/candidates/${encodeURIComponent(candidate.candidate_id)}/correct`, {
              method: "POST", body: { value },
            });
            loadMemory();
          } catch (err) { pushLog("error", err.message); }
        });
        const reject = document.createElement("button");
        reject.type = "button";
        reject.className = "ghost danger";
        reject.textContent = "Reject";
        reject.addEventListener("click", async () => {
          try {
            await api(`/api/v1/memory/candidates/${encodeURIComponent(candidate.candidate_id)}/reject`, { method: "POST", body: {} });
            loadCandidates();
          } catch (err) { pushLog("error", err.message); }
        });
        actions.append(accept, correct, reject);
        card.append(copy, actions);
        el.candidateList.appendChild(card);
      });
    } catch (err) {
      el.candidateList.replaceChildren(emptyState(`Candidates unavailable: ${err.message}`));
    }
  }

  async function loadEpisodes() {
    if (!el.episodeList) return;
    try {
      const data = await api("/api/v1/brain/episodes");
      const rows = data.episodes || [];
      el.episodeList.replaceChildren();
      if (!rows.length) {
        el.episodeList.appendChild(emptyState("No episodes consolidated yet."));
        return;
      }
      rows.forEach((episode) => {
        const row = moduleRow(
          episode.summary || episode.episode_id,
          `${(episode.ended_at || episode.started_at || "").slice(0, 16).replace("T", " ")} · ${episode.status || "ready"}`,
          (episode.status || "EPISODE").toUpperCase(),
        );
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "ghost danger";
        remove.textContent = "Delete";
        remove.addEventListener("click", async () => {
          if (!window.confirm("Hide this episode summary?")) return;
          try {
            await api(`/api/v1/brain/episodes/${encodeURIComponent(episode.episode_id)}`, { method: "DELETE" });
            loadEpisodes();
          } catch (err) { pushLog("error", err.message); }
        });
        row.appendChild(remove);
        el.episodeList.appendChild(row);
      });
    } catch (err) {
      el.episodeList.replaceChildren(emptyState(`Episodes unavailable: ${err.message}`));
    }
  }

  async function loadBriefing() {
    if (!el.briefingStatus) return;
    try {
      const data = await api("/api/v1/briefing");
      const delivery = data.delivery;
      el.briefingStatus.replaceChildren();
      if (!delivery) {
        el.briefingStatus.appendChild(emptyState("No briefing has been delivered yet."));
        return;
      }
      el.briefingStatus.appendChild(moduleRow(
        delivery.mission_id || `Briefing ${delivery.local_date || ""}`.trim() || "Latest briefing",
        [
          delivery.local_date ? `date ${delivery.local_date}` : "",
          delivery.detail || "",
          delivery.created_at ? String(delivery.created_at).slice(0, 16).replace("T", " ") : "",
        ].filter(Boolean).join(" · ") || "Delivery recorded.",
        String(delivery.status || "READY").toUpperCase(),
      ));
    } catch (err) {
      el.briefingStatus.replaceChildren(emptyState(`Briefing unavailable: ${err.message}`));
    }
  }

  function renderMemory(entries) {
    el.memoryList.innerHTML = "";
    if (!entries.length) {
      const empty = document.createElement("div");
      empty.className = "memory-empty";
      empty.textContent = memoryQuery
        ? `Nothing matches "${memoryQuery}".`
        : "Nothing stored yet. Jarvis learns as you talk to it.";
      el.memoryList.appendChild(empty);
      return;
    }
    entries.forEach((entry) => el.memoryList.appendChild(renderMemoryEntry(entry)));
  }

  function renderMemoryEntry(entry) {
    const node = document.createElement("div");
    node.className = "memory-entry";

    const head = document.createElement("div");
    head.className = "memory-head";
    head.innerHTML =
      `<span class="memory-scope">${escapeHtml(entry.scope)}</span>` +
      `<span class="memory-key">${escapeHtml(entry.mem_key)}</span>`;
    node.appendChild(head);

    const value = document.createElement("div");
    value.className = "memory-value";
    value.textContent = entry.value;
    node.appendChild(value);

    const meta = document.createElement("div");
    meta.className = "memory-meta";
    const learned = (entry.created_at || "").slice(0, 10);
    const source = entry.source || "unknown";
    let provenance = `learned ${learned} · from ${source}`;
    if (entry.source_ref) provenance += ` · ${entry.source_ref}`;
    if (entry.sensitivity === "private") provenance += " · private";
    if (entry.supersedes) provenance += " · corrected";
    if (entry.similarity !== undefined) provenance += ` · ${Math.round(entry.similarity * 100)}% match`;
    meta.innerHTML = `<span>${escapeHtml(provenance)}</span>`;

    const actions = document.createElement("div");
    actions.className = "memory-actions";

    const edit = document.createElement("button");
    edit.textContent = "edit";
    edit.addEventListener("click", async () => {
      if (value.isContentEditable) {
        const nextValue = value.textContent.trim();
        edit.disabled = true;
        try {
          await api(`/api/v1/memory/${encodeURIComponent(entry.entry_id)}`, {
            method: "PUT", body: { value: nextValue },
          });
          // Only leave edit mode after the server accepts the write.
          value.contentEditable = "false";
          value.textContent = nextValue;
          edit.textContent = "edit";
          pushLog("system", `Memory updated: ${entry.mem_key}`);
          loadMemory();
        } catch (err) {
          pushLog("error", err.message);
        } finally {
          edit.disabled = false;
        }
      } else {
        value.contentEditable = "true";
        value.focus();
        edit.textContent = "save";
      }
    });

    const remove = document.createElement("button");
    remove.className = "danger";
    remove.textContent = "delete";
    remove.addEventListener("click", async () => {
      // Direct deletion by the user needs no approval gate -- that gate exists
      // to hold agents accountable to the human, and this is the human.
      if (!confirm(`Delete "${entry.mem_key}" from ${entry.scope} memory?`)) return;
      try {
        await api(`/api/v1/memory/${encodeURIComponent(entry.entry_id)}`, { method: "DELETE" });
        pushLog("system", `Memory deleted: ${entry.mem_key}`);
        loadMemory();
      } catch (err) {
        pushLog("error", err.message);
      }
    });

    actions.append(edit, remove);
    meta.appendChild(actions);
    node.appendChild(meta);
    return node;
  }

  el.memoryForm.addEventListener("submit", (e) => {
    e.preventDefault();
    memoryQuery = el.memoryQuery.value.trim();
    loadMemory();
  });

  el.memoryClear?.addEventListener("click", () => {
    memoryQuery = "";
    el.memoryQuery.value = "";
    loadMemory();
  });

  el.memoryScopeSelect?.addEventListener("change", () => {
    setMemoryScope(el.memoryScopeSelect.value);
  });

  $("candidates-refresh")?.addEventListener("click", loadCandidates);
  $("episodes-refresh")?.addEventListener("click", loadEpisodes);
  $("briefing-refresh")?.addEventListener("click", loadBriefing);

  el.memoryAddForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const key = el.memoryNewKey.value.trim();
    const value = el.memoryNewValue.value.trim();
    if (!key || !value) return;
    try {
      await api("/api/v1/memory", {
        method: "POST",
        body: { scope: memoryScope === "all" ? "user" : memoryScope, key, value },
      });
      el.memoryNewKey.value = "";
      el.memoryNewValue.value = "";
      memoryQuery = "";
      el.memoryQuery.value = "";
      loadMemory();
    } catch (err) {
      pushLog("error", err.message);
    }
  });

  // -------------------------------------------------------- Claude import

  function renderClaudeProposals(target, statusNode, payload) {
    if (!target) return;
    target.replaceChildren();
    const rows = payload.proposals || [];
    if (statusNode) {
      statusNode.textContent = payload.batch_id
        ? `Batch ${payload.batch_id} · ${payload.proposal_count ?? rows.length} proposal(s)` +
          (payload.quarantined_count != null ? ` · ${payload.quarantined_count} quarantined` : "") +
          (payload.note ? ` · ${payload.note}` : "")
        : "No Claude import loaded.";
    }
    if (!rows.length) {
      target.appendChild(emptyState("No proposals in this batch."));
      return;
    }
    rows.forEach((row) => {
      const card = document.createElement("article");
      card.className = "module-row brain-candidate";
      const copy = document.createElement("div");
      copy.className = "row-copy";
      const title = document.createElement("strong");
      title.textContent = row.candidate_id;
      const detail = document.createElement("small");
      detail.textContent = `${row.text || ""} · ${row.candidate_type || "note"} · ${row.status || "proposed"}`;
      copy.append(title, detail);
      const actions = document.createElement("div");
      actions.className = "brain-actions";
      if (row.status === "proposed") {
        const accept = document.createElement("button");
        accept.type = "button";
        accept.className = "ghost";
        accept.textContent = "Accept";
        accept.addEventListener("click", async () => {
          try {
            await api(`/api/v1/imports/claude/candidates/${encodeURIComponent(row.candidate_id)}/accept`, {
              method: "POST", body: {},
            });
            await loadClaudeBatch(claudeBatchId);
            loadMemory();
          } catch (err) {
            pushLog("error", err.message);
            if (statusNode) statusNode.textContent = err.message;
          }
        });
        actions.appendChild(accept);
      }
      card.append(copy, actions);
      target.appendChild(card);
    });
  }

  async function loadClaudeBatch(batchId) {
    if (!batchId) return;
    claudeBatchId = batchId;
    localStorage.setItem("jarvis.claude_batch", batchId);
    try {
      const data = await api(`/api/v1/imports/claude/${encodeURIComponent(batchId)}`);
      renderClaudeProposals($("claude-import-list"), $("claude-import-status"), data);
      renderClaudeProposals($("insights-claude-list"), $("insights-claude-status"), data);
      if ($("insights-claude-batch")) $("insights-claude-batch").value = batchId;
    } catch (err) {
      const message = `Claude import unavailable: ${err.message}`;
      if ($("claude-import-status")) $("claude-import-status").textContent = message;
      if ($("insights-claude-status")) $("insights-claude-status").textContent = message;
      $("claude-import-list")?.replaceChildren(emptyState(message));
      $("insights-claude-list")?.replaceChildren(emptyState(message));
    }
  }

  $("claude-import-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = $("claude-import-file")?.files?.[0];
    const status = $("claude-import-status");
    if (!file) {
      if (status) status.textContent = "Choose a Claude export ZIP first.";
      return;
    }
    if (status) status.textContent = "Uploading preview…";
    try {
      const bytes = await file.arrayBuffer();
      const preview = await binaryApi(
        "/api/v1/imports/claude/preview",
        bytes,
        file.type || "application/zip",
      );
      claudeBatchId = preview.batch_id || "";
      if (claudeBatchId) localStorage.setItem("jarvis.claude_batch", claudeBatchId);
      renderClaudeProposals($("claude-import-list"), status, preview);
      renderClaudeProposals($("insights-claude-list"), $("insights-claude-status"), preview);
      if ($("insights-claude-batch") && claudeBatchId) $("insights-claude-batch").value = claudeBatchId;
    } catch (err) {
      if (status) status.textContent = err.message;
      pushLog("error", err.message);
    }
  });

  $("insights-claude-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const batchId = $("insights-claude-batch")?.value.trim();
    if (!batchId) {
      if ($("insights-claude-status")) $("insights-claude-status").textContent = "Enter a batch id.";
      return;
    }
    await loadClaudeBatch(batchId);
  });

  // -------------------------------------------------------- personal datasets

  async function loadDatasets() {
    try {
      const result = await api("/api/v1/datasets");
      renderDatasets(result.datasets || []);
    } catch (err) {
      el.datasetList.textContent = `Could not load dataset status: ${err.message}`;
    }
  }

  function renderDatasets(datasets) {
    el.datasetList.replaceChildren();
    if (!datasets.length) {
      const empty = document.createElement("p");
      empty.className = "memory-empty";
      empty.textContent = "No datasets indexed yet.";
      el.datasetList.appendChild(empty);
      return;
    }
    datasets.forEach((dataset) => {
      const card = document.createElement("article");
      card.className = "dataset-item";
      const heading = document.createElement("div");
      heading.className = "dataset-item-heading";
      const title = document.createElement("strong");
      title.textContent = dataset.label;
      const state = document.createElement("span");
      state.className = `dataset-state ${escapeHtml(dataset.status)}`;
      state.textContent = dataset.status;
      heading.append(title, state);
      const counts = document.createElement("p");
      counts.className = "dataset-counts";
      counts.textContent = `${dataset.files_processed}/${dataset.files_total} files · ${dataset.records_total} text records · ${dataset.chunks_total} searchable chunks · ${dataset.skipped_count} skipped · ${dataset.quarantined_count} quarantined`;
      const progress = document.createElement("progress");
      progress.max = Math.max(1, dataset.files_total);
      progress.value = dataset.files_processed;
      progress.setAttribute("aria-label", `Processing ${dataset.label}`);
      const detail = document.createElement("small");
      detail.className = "dataset-detail";
      detail.textContent = dataset.error || `${(dataset.bytes_total / 1024 / 1024).toFixed(2)} MB · ${dataset.updated_at || dataset.created_at || ""}`;
      const actions = document.createElement("div");
      actions.className = "dataset-actions";
      const undo = document.createElement("button");
      undo.type = "button";
      undo.className = "ghost danger";
      undo.textContent = "Undo / remove";
      undo.addEventListener("click", async () => {
        if (!confirm(`Remove “${dataset.label}” and all ${dataset.chunks_total} indexed chunks?`)) return;
        try {
          await api(`/api/v1/datasets/${encodeURIComponent(dataset.batch_id)}`, { method: "DELETE", body: { confirm: true } });
          el.datasetStatus.textContent = `Removed ${dataset.label}.`;
          loadDatasets();
        } catch (err) { el.datasetStatus.textContent = err.message; }
      });
      const report = document.createElement("button");
      report.type = "button";
      report.className = "ghost";
      report.textContent = "Show skipped / quarantined details";
      const issueList = document.createElement("ul");
      issueList.className = "dataset-issues hidden";
      let issuesLoaded = false;
      report.addEventListener("click", async () => {
        if (!issuesLoaded) {
          report.disabled = true;
          issueList.replaceChildren();
          try {
            const response = await api(`/api/v1/datasets/${encodeURIComponent(dataset.batch_id)}/issues`);
            const reasons = {
              unsupported_format: "Unsupported file type",
              empty_text: "No text content",
              sensitive_metadata: "Sensitive metadata excluded",
              invalid_text_or_json: "Could not parse text/JSON",
              unsafe_archive_path: "Unsafe archive path",
              member_size_limit: "Archive member exceeded size limit",
              text_size_limit: "Text file exceeded size limit",
              archive_rejected: "Archive rejected by safety limits",
              archive_or_file_rejected: "File rejected by safety limits",
              document_truncated: "Text record truncated at the configured limit",
              credential_pattern_password: "Possible password keyword match",
              credential_pattern_authorization: "Possible authorization keyword match",
              credential_pattern_secret: "Possible secret keyword match",
              credential_pattern_token: "Possible token keyword match",
              credential_pattern_api_key: "Possible API key keyword match",
              credential_pattern_access_key: "Possible access key keyword match",
              credential_pattern_private_key: "Possible private key keyword match",
            };
            if (!response.issues.length) {
              const empty = document.createElement("li");
              empty.textContent = "No skipped or quarantined records.";
              issueList.appendChild(empty);
            }
            response.issues.forEach((issue) => {
              const item = document.createElement("li");
              const summary = document.createElement("strong");
              summary.textContent = `${issue.occurrences}× ${reasons[issue.reason] || issue.reason} · ${issue.source_path}`;
              item.appendChild(summary);
              if (issue.preview) {
                const preview = document.createElement("pre");
                preview.className = "dataset-issue-preview";
                preview.textContent = issue.preview;
                item.appendChild(preview);
              } else {
                const noPreview = document.createElement("small");
                noPreview.textContent = "No text preview (for example: an empty record or unsupported binary file).";
                item.appendChild(noPreview);
              }
              issueList.appendChild(item);
            });
            issuesLoaded = true;
          } catch (err) {
            const failure = document.createElement("li");
            failure.textContent = `Could not load report: ${err.message}`;
            issueList.appendChild(failure);
            pushLog("error", `Dataset issues failed: ${err.message}`);
          } finally { report.disabled = false; }
        }
        const showing = issueList.classList.toggle("hidden");
        report.textContent = showing ? "Show skipped / quarantined details" : "Hide import details";
      });
      actions.append(report, undo);
      card.append(heading, counts, progress, detail, actions, issueList);
      el.datasetList.appendChild(card);
    });
    if (datasets.some((item) => item.status === "queued" || item.status === "processing")) {
      window.clearTimeout(datasetPoll);
      datasetPoll = window.setTimeout(loadDatasets, 1300);
    }
  }

  let datasetPoll = 0;
  el.datasetRefresh.addEventListener("click", loadDatasets);
  el.datasetUploadForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const files = [...(el.datasetFiles.files || []), ...(el.datasetFolder.files || [])];
    if (!files.length) { el.datasetStatus.textContent = "Choose one or more files or a folder."; return; }
    const form = new FormData();
    files.forEach((file) => form.append("files", file, file.webkitRelativePath || file.name));
    el.datasetStatus.textContent = `Uploading ${files.length} file(s)…`;
    try {
      const created = await uploadApi("/api/v1/datasets/import", form);
      el.datasetStatus.textContent = `Upload accepted (${created.files_total} files). Tracking local indexing progress below.`;
      el.datasetFiles.value = "";
      el.datasetFolder.value = "";
      await loadDatasets();
    } catch (err) {
      el.datasetStatus.textContent = `Dataset upload failed: ${err.message}`;
    }
  });
  el.datasetSearchForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const query = el.datasetQuery.value.trim();
    el.datasetResults.replaceChildren();
    if (!query) return;
    try {
      const result = await api(`/api/v1/datasets/search?q=${encodeURIComponent(query)}`);
      if (!result.results.length) {
        el.datasetResults.textContent = "No matches in ready datasets.";
        return;
      }
      result.results.forEach((row) => {
        const item = document.createElement("article");
        item.className = "dataset-result";
        const source = document.createElement("small");
        source.textContent = `${row.label} · ${row.file_name}`;
        const excerpt = document.createElement("p");
        excerpt.textContent = row.content;
        item.append(source, excerpt);
        el.datasetResults.appendChild(item);
      });
    } catch (err) { el.datasetResults.textContent = `Search failed: ${err.message}`; }
  });

  // ----------------------------------------------------------------- logs

  function pushLog(kind, message) {
    const line = document.createElement("div");
    line.className = `log-line ${kind}`;
    const time = new Date().toLocaleTimeString([], { hour12: false });
    line.innerHTML = `<span class="log-time">${time}</span><span class="log-msg">${escapeHtml(message)}</span>`;
    el.logs.appendChild(line);
    while (el.logs.children.length > 200) el.logs.removeChild(el.logs.firstChild);
    el.logs.scrollTop = el.logs.scrollHeight;
  }

  function stopSocket() {
    keepSocket = false;
    if (socketRetryTimer) window.clearTimeout(socketRetryTimer);
    if (socketHeartbeat) window.clearInterval(socketHeartbeat);
    socketRetryTimer = null;
    socketHeartbeat = null;
    if (!socket) return;
    const current = socket;
    socket = null;
    current.close();
  }

  function connectSocket() {
    if (!keepSocket) return;
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const qs = token ? `?token=${encodeURIComponent(token)}` : "";
    const url = `${scheme}://${location.host}/ws/logs${qs}`;

    const current = new WebSocket(url);
    socket = current;
    current.addEventListener("open", () => {
      socketRetryTimer = null;
      socketRetryMs = 1000;
      if (!socketWasConnected) pushLog("system", "Live telemetry connected.");
      socketWasConnected = true;
      if (socketHeartbeat) window.clearInterval(socketHeartbeat);
      socketHeartbeat = window.setInterval(() => {
        if (current.readyState === WebSocket.OPEN) current.send(JSON.stringify({ type: "ping" }));
      }, 20_000);
    });
    current.addEventListener("message", (evt) => {
      try {
        const data = JSON.parse(evt.data);
        if (data.type === "pong") return;
        pushLog(data.event || "system", data.message || "");
        // Server-pushed updates keep the panel live; the poll is only a
        // fallback for events that arrive while the socket is reconnecting.
        if (["mission", "task", "approval"].includes(data.event)) refreshMissions();
      } catch (_) {
        pushLog("system", evt.data);
      }
    });
    current.addEventListener("close", (event) => {
      if (socketHeartbeat) window.clearInterval(socketHeartbeat);
      socketHeartbeat = null;
      if (socket === current) socket = null;
      if (!keepSocket) return;
      // Auth rejection (1008) with an expired/missing token must not loop.
      if (event.code === 1008 || event.code === 4401) {
        keepSocket = false;
        pushLog("error", "Live telemetry rejected the session token.");
        expireSession();
        return;
      }
      if (socketWasConnected) pushLog("system", "Live telemetry disconnected; reconnecting.");
      socketRetryTimer = window.setTimeout(connectSocket, socketRetryMs);
      socketRetryMs = Math.min(socketRetryMs * 2, 30_000);
    });
    current.addEventListener("error", () => current.close());
  }

  el.logsToggle.addEventListener("click", () => setPage("insights"));

  el.exportBtn.addEventListener("click", async () => {
    // fetch (not a plain link) so the session token travels with the request.
    el.exportBtn.disabled = true;
    try {
      const res = await fetch("/api/v1/dataset/export", { headers: authHeaders() });
      if (!res.ok) throw new Error(`Export failed (${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `jarvis-dataset-${Date.now()}.jsonl`;
      a.click();
      URL.revokeObjectURL(url);
      pushLog("system", "Dataset exported.");
    } catch (err) {
      pushLog("error", err.message);
    } finally {
      el.exportBtn.disabled = false;
    }
  });

  async function refreshStats() {
    try {
      const s = await api("/api/v1/telemetry/stats");
      el.stats.textContent =
        `${s.turns_logged} turns · ${s.mood_checkins} check-ins · ${s.training_examples_ready} training-ready`;
    } catch (err) {
      pushLog("error", `Telemetry stats unavailable: ${err.message}`);
    }
  }

  // ----------------------------------------------------------------- boot

  function renderHealth(health) {
    const engines = health.engines || {};
    const degraded = engines.degraded;
    const live = degraded ? "echo (no key)" : (engines.available || []).filter((e) => e !== "echo").join(" + ");

    el.engineBadge.textContent = live;
    el.engineBadge.className = `badge ${degraded ? "warn" : "good"}`;

    el.storageBadge.textContent = health.storage_durable ? "postgres" : "sqlite (ephemeral)";
    el.storageBadge.className = `badge ${health.storage_durable ? "good" : "warn"}`;

    const warnings = [];
    if (degraded) {
      warnings.push("No model key configured — replies come from the local fallback engine. Set GROQ_API_KEY or GEMINI_API_KEY.");
    }
    if (!health.storage_durable) {
      warnings.push("SQLite on an ephemeral host: check-ins are wiped on redeploy. Set DATABASE_URL to keep them.");
    }
    if (warnings.length) {
      el.banner.textContent = warnings.join(" ");
      el.banner.classList.remove("hidden");
    } else {
      el.banner.classList.add("hidden");
    }
  }

  async function boot() {
    try {
      const [greetData, health] = await Promise.all([
        api("/api/v1/greeting"),
        fetch("/health").then(async (r) => {
          if (!r.ok) throw new Error(`Health check failed (${r.status})`);
          return r.json();
        }),
      ]);

      el.greeting.textContent = greetData.greeting + ".";
      renderMoodScale(greetData.mood_scale);
      renderHealth(health);

      // Reuse the stored session so a reload doesn't fragment the trajectory
      // log. Validated with a cheap existence check — never an LLM call.
      sessionId = localStorage.getItem(SESSION_KEY);
      let reused = false;
      if (sessionId) {
        const check = await api(`/api/v1/session/${encodeURIComponent(sessionId)}`);
        reused = check.exists;   // false once ephemeral storage wipes the row
      }
      if (!reused) {
        const s = await api("/api/v1/session/start", {
          method: "POST",
          body: { client_type: window.matchMedia("(display-mode: standalone)").matches ? "IOS_PWA" : "WEB_PWA", user_agent: navigator.userAgent },
        });
        sessionId = s.session_id;
        localStorage.setItem(SESSION_KEY, sessionId);
      } else {
        await loadSessionTranscript(sessionId);
      }
      await refreshSessions();

      el.subtitle.textContent = "Jarvis is listening.";
      keepSocket = true;
      connectSocket();
      loadTrend();
      refreshStats();
      refreshMissions();
      renderScopeChips();
      loadMemory();
      loadTodos();
      refreshFleet();
      refreshDevices();
      refreshAdapters();
      refreshAgents();
      refreshTools();
      refreshSkillRequests();
      refreshUsage();
      refreshProviderStatus();
      if (activePage === "agency") refreshAgency();
    } catch (err) {
      if (err.unauthorized) {
        clearToken();
        showLock("Session expired — enter your passcode.");
        return;
      }
      el.subtitle.textContent = `Couldn't connect: ${err.message}`;
    }
  }

  async function start() {
    // A build that stored the passcode exchanges it once, then forgets it.
    const legacy = localStorage.getItem(PASSCODE_KEY);
    if (!token && legacy) {
      try {
        await login(legacy);
      } catch (_) {
        localStorage.removeItem(PASSCODE_KEY);
      }
    }
    // Never probe /api/v1/greeting before auth — that paints a 401 on every
    // cold load. Use public /health.auth_enabled for the loopback exception
    // (no passcode configured) so the lock screen stays out of the way.
    if (!token) {
      try {
        const healthRes = await fetch("/health");
        if (!healthRes.ok) throw new Error(`Health check failed (${healthRes.status})`);
        const health = await healthRes.json();
        if (health.auth_enabled) {
          showLock();
          return;
        }
      } catch (err) {
        el.app.classList.remove("hidden");
        el.subtitle.textContent = `Couldn't connect: ${err.message}`;
        return;
      }
    }
    try {
      el.app.classList.remove("hidden");
      await boot();
    } catch (err) {
      if (err.unauthorized) {
        clearToken();
        showLock("Session expired — enter your passcode.");
      } else if (err.locked) {
        showLock(err.message);
      } else {
        el.app.classList.remove("hidden");
        el.subtitle.textContent = `Couldn't connect: ${err.message}`;
      }
    }
  }

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
  }

  start();
})();
