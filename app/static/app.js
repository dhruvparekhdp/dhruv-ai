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
    micBtn: $("mic-btn"), autoSpeak: $("auto-speak"),
    chatHistorySelect: $("chat-history-select"), newChatBtn: $("new-chat-btn"),
    logsToggle: $("logs-toggle"), logsPanel: $("logs-panel"), logs: $("logs"),
    logoutBtn: $("logout-btn"),
    stats: $("stats"), exportBtn: $("export-btn"),
    engineBadge: $("engine-badge"), storageBadge: $("storage-badge"),
    missionForm: $("mission-form"), missionInput: $("mission-input"), missionList: $("mission-list"),
    workshopForm: $("workshop-form"), workshopMission: $("workshop-mission"),
    workshopTask: $("workshop-task"), workshopUrl: $("workshop-url"),
    workshopGrants: $("workshop-grants"), workshopDetail: $("workshop-detail"),
    taskForm: $("task-form"), taskTitle: $("task-title"), taskDue: $("task-due"), taskList: $("task-list"),
    alertList: $("alert-list"),
    approvals: $("approvals"), approvalList: $("approval-list"),
    memoryForm: $("memory-search-form"), memoryQuery: $("memory-query"),
    memoryScopes: $("memory-scopes"), memoryMethod: $("memory-method"),
    memoryList: $("memory-list"), memoryAddForm: $("memory-add-form"),
    memoryNewKey: $("memory-new-key"), memoryNewValue: $("memory-new-value"),
    todoVerdict: $("todo-verdict"), todoNext: $("todo-next"), todoAddForm: $("todo-add-form"),
    todoTitle: $("todo-title"), todoList: $("todo-list"),
  };

  let token = localStorage.getItem(TOKEN_KEY) || "";
  let sessionId = null;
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
    development: ["ENGINEERING WORKSPACE", "Development studio", "Repositories, code workspaces, checks, and browser tools."],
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
    if (page === "approvals") refreshApprovals();
    if (page === "missions") refreshMissions();
    if (page === "development") refreshDevelopment();
    if (page === "tasks") { refreshTasks(); loadTodos(); }
    if (page === "memory") loadMemory();
    if (page === "alerts") { refreshAlerts(); refreshAdapters(); }
    if (page === "fleet") { refreshFleet(); refreshDevices(); }
    if (page === "agents") { refreshAgents(); refreshTools(); }
    if (page === "insights") refreshUsage();
    if (page === "providers") refreshProviderStatus();
  }

  document.querySelectorAll("[data-page-target]").forEach((button) => {
    button.addEventListener("click", () => setPage(button.dataset.pageTarget));
  });
  document.querySelectorAll("[data-go-page]").forEach((button) => {
    button.addEventListener("click", () => setPage(button.dataset.goPage));
  });
  window.addEventListener("hashchange", () => setPage(location.hash.slice(1), false));
  setPage(validPages.has(location.hash.slice(1)) ? location.hash.slice(1) : "overview", false);

  // ---------------------------------------------------------------- utils

  const escapeHtml = (s) =>
    String(s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function authHeaders() {
    return token ? { Authorization: `Bearer ${token}` } : {};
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
      const err = new Error("Unauthorized");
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
    node.textContent = text;
    el.messages.appendChild(node);
    el.messages.scrollTop = el.messages.scrollHeight;
    return node;
  }

  function addMeta(trajectoryId, provider, latencyMs) {
    const meta = document.createElement("div");
    meta.className = "msg-meta";
    meta.innerHTML =
      `<span>${escapeHtml(provider)} · ${latencyMs}ms</span>` +
      `<button class="rate-btn" data-rating="1" aria-label="Good reply">👍</button>` +
      `<button class="rate-btn" data-rating="-1" aria-label="Bad reply">👎</button>`;

    meta.querySelectorAll(".rate-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const rating = Number(btn.dataset.rating);
        try {
          await api("/api/v1/feedback", { method: "POST", body: { trajectory_id: trajectoryId, rating } });
          meta.querySelectorAll(".rate-btn").forEach((b) => b.classList.remove("rated"));
          btn.classList.add("rated");
          refreshStats();
        } catch (err) {
          pushLog("error", `Feedback failed: ${err.message}`);
        }
      });
    });

    el.messages.appendChild(meta);
    el.messages.scrollTop = el.messages.scrollHeight;
  }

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
    } catch (_) { /* trend is decorative */ }
  }

  // ----------------------------------------------------------------- chat

  async function refreshChatHistory() {
    if (!el.chatHistorySelect) return;
    try {
      const data = await api("/api/v1/sessions?limit=30");
      const sessions = data.sessions || [];
      el.chatHistorySelect.innerHTML = '<option value="">Recent chats…</option>';
      sessions.forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s.session_id;
        opt.textContent = `${s.title} (${s.turn_count})`;
        if (s.session_id === sessionId) opt.selected = true;
        el.chatHistorySelect.appendChild(opt);
      });
    } catch (_) { /* history is optional */ }
  }

  async function loadSessionTurns(targetSessionId) {
    if (!targetSessionId) return;
    try {
      const data = await api(`/api/v1/session/${encodeURIComponent(targetSessionId)}/turns?limit=100`);
      sessionId = targetSessionId;
      localStorage.setItem(SESSION_KEY, sessionId);
      el.messages.innerHTML = "";
      (data.turns || []).forEach((turn) => {
        if (turn.user) addMessage(turn.user, "user");
        if (turn.assistant) {
          addMessage(turn.assistant, "jarvis");
          addMeta(turn.trajectory_id, turn.provider, 0);
        }
      });
    } catch (err) {
      addMessage(`Failed to load chat: ${err.message}`, "error");
    }
  }

  async function startNewChat() {
    try {
      const s = await api("/api/v1/session/start", {
        method: "POST",
        body: {
          client_type: window.matchMedia("(display-mode: standalone)").matches ? "IOS_PWA" : "WEB_PWA",
          user_agent: navigator.userAgent,
        },
      });
      sessionId = s.session_id;
      localStorage.setItem(SESSION_KEY, sessionId);
      el.messages.innerHTML = "";
      await refreshChatHistory();
    } catch (err) {
      addMessage(`Failed to start new chat: ${err.message}`, "error");
    }
  }

  if (el.chatHistorySelect) {
    el.chatHistorySelect.addEventListener("change", (e) => {
      const chosen = e.target.value;
      if (chosen && chosen !== sessionId) loadSessionTurns(chosen);
    });
  }
  if (el.newChatBtn) {
    el.newChatBtn.addEventListener("click", startNewChat);
  }

  function speakText(text) {
    if (!("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(String(text).slice(0, 600));
    u.lang = "en-IN";
    window.speechSynthesis.speak(u);
  }

  if (el.micBtn) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      el.micBtn.title = "Speech recognition unavailable in this browser";
    } else {
      const rec = new SpeechRec();
      rec.lang = "en-IN";
      rec.interimResults = false;
      el.micBtn.addEventListener("click", () => {
        el.micBtn.textContent = "⏺";
        rec.start();
      });
      rec.onresult = (ev) => {
        const heard = ev.results?.[0]?.[0]?.transcript || "";
        el.micBtn.textContent = "🎤";
        if (heard) {
          el.chatInput.value = heard;
          el.chatForm.requestSubmit();
        }
      };
      rec.onerror = () => { el.micBtn.textContent = "🎤"; };
      rec.onend = () => { el.micBtn.textContent = "🎤"; };
    }
  }

  el.chatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const prompt = el.chatInput.value.trim();
    if (!prompt) return;

    el.chatInput.value = "";
    addMessage(prompt, "user");
    const pending = addMessage("Jarvis is thinking…", "jarvis pending");
    document.body.classList.add("jarvis-thinking");

    try {
      const data = await api("/api/v1/command", { method: "POST", body: { session_id: sessionId, prompt } });
      pending.remove();
      addMessage(data.response, "jarvis");
      addMeta(data.trajectory_id, data.provider, data.latency_ms);
      if (el.autoSpeak?.checked) speakText(data.response);
      refreshStats();
      refreshChatHistory();
    } catch (err) {
      pending.remove();
      addMessage(`Failed: ${err.message}`, "error");
    } finally {
      document.body.classList.remove("jarvis-thinking");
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
      const list = await api("/api/v1/missions?limit=5");
      $("mission-nav-count").textContent = list.missions.length ? String(list.missions.length) : "";
      el.missionList.innerHTML = "";

      for (const summary of list.missions) {
        const full = await api(`/api/v1/missions/${encodeURIComponent(summary.mission_id)}`);
        if (ACTIVE_STATUSES.has(full.status)) anyActive = true;
        el.missionList.appendChild(renderMission(full));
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

  // ----------------------------------------------------- Development studio
  let selectedDevWorkspace = "";
  let devMissionRows = [];

  function devStatus(text) {
    $("dev-status").textContent = text;
  }

  async function loadDevMissionTasks() {
    const missionSelect = $("dev-mission");
    const taskSelect = $("dev-task");
    const missionId = missionSelect.value;
    taskSelect.replaceChildren(new Option(missionId ? "Loading tasks…" : "Choose a mission first…", ""));
    taskSelect.disabled = true;
    if (!missionId) return;
    try {
      const mission = await api(`/api/v1/missions/${encodeURIComponent(missionId)}`);
      const tasks = mission.tasks || [];
      taskSelect.replaceChildren(new Option(tasks.length ? "Choose a task…" : "This mission has no tasks", ""));
      tasks.forEach((task) => {
        const label = `${task.agent_id || "task"} · ${task.objective || task.task_id} · ${task.status}`;
        taskSelect.add(new Option(label, task.task_id));
      });
      taskSelect.disabled = tasks.length === 0;
    } catch (err) {
      taskSelect.replaceChildren(new Option(`Could not load tasks: ${err.message}`, ""));
    }
  }

  function renderDevWorkspace(workspace) {
    const row = document.createElement("article");
    row.className = "dev-workspace-row";
    const copy = document.createElement("div");
    copy.className = "module-row-copy";
    const title = document.createElement("strong");
    title.textContent = workspace.source_url || workspace.source_repo_id || `Task ${workspace.task_id}`;
    const detail = document.createElement("small");
    detail.textContent = `${workspace.state} · ${workspace.sandbox_runtime || "runtime unknown"} · ${workspace.task_branch || "no branch"}`;
    copy.append(title, detail);
    const open = document.createElement("button");
    open.type = "button";
    open.className = "ghost";
    open.textContent = "Open";
    open.addEventListener("click", () => selectDevWorkspace(workspace));
    row.append(copy, open);
    return row;
  }

  function renderDevMetrics(workspaces) {
    const root = $("dev-metrics");
    root.replaceChildren();
    const onlineRuntime = workspaces.filter((item) => item.sandbox_runtime && item.sandbox_runtime !== "UNCONFIGURED").length;
    const items = [
      ["WORKSPACES", String(workspaces.length)],
      ["READY", String(workspaces.filter((item) => item.state === "READY").length)],
      ["SANDBOX CONFIGURED", String(onlineRuntime)],
      ["BROWSER", "NOT CONNECTED"],
    ];
    items.forEach(([label, value]) => {
      const card = document.createElement("article");
      card.className = "studio-metric";
      const small = document.createElement("small"); small.textContent = label;
      const strong = document.createElement("strong"); strong.textContent = value;
      card.append(small, strong); root.appendChild(card);
    });
  }

  async function refreshDevelopment() {
    const list = $("dev-workspace-list");
    if (!list) return;
    list.replaceChildren(emptyState("Loading project workspaces…"));
    try {
      const [workspaceData, missionData] = await Promise.all([
        api("/api/v1/project-workspaces?limit=100"),
        api("/api/v1/missions?limit=100"),
      ]);
      const workspaces = workspaceData.workspaces || [];
      devMissionRows = missionData.missions || [];
      renderDevMetrics(workspaces);
      $("dev-workspace-count").textContent = String(workspaces.length);
      const missionSelect = $("dev-mission");
      const currentMission = missionSelect.value;
      missionSelect.replaceChildren(new Option("Choose a mission…", ""));
      devMissionRows.forEach((mission) => {
        missionSelect.add(new Option(`${mission.goal} · ${mission.status}`, mission.mission_id));
      });
      if (devMissionRows.some((item) => item.mission_id === currentMission)) missionSelect.value = currentMission;
      else if (devMissionRows.length === 1) missionSelect.value = devMissionRows[0].mission_id;
      if (missionSelect.value) await loadDevMissionTasks();
      else {
        $("dev-task").replaceChildren(new Option("Choose a mission first…", ""));
        $("dev-task").disabled = true;
      }
      list.replaceChildren();
      if (!workspaces.length) list.appendChild(emptyState("No project workspaces yet. Start one from a mission task above."));
      workspaces.forEach((workspace) => list.appendChild(renderDevWorkspace(workspace)));
      const browserStatus = $("dev-browser-status");
      browserStatus.textContent = "WORKER NOT CONNECTED";
      $("dev-browser-title").textContent = "No interactive browser worker is enrolled.";
    } catch (err) {
      list.replaceChildren(emptyState(`Development data unavailable: ${err.message}`));
      renderDevMetrics([]);
    }
  }

  function selectDevWorkspace(workspace) {
    selectedDevWorkspace = workspace.workspace_id;
    $("dev-selected-state").textContent = workspace.state;
    $("dev-detail-summary").textContent = `${workspace.workspace_id} · mission ${workspace.mission_id} · task ${workspace.task_id} · ${workspace.source_revision || "repository not imported"}`;
    const actions = $("dev-workspace-actions");
    actions.replaceChildren();
    refreshDevGrants(workspace.workspace_id);
    const action = (label, fn, primary = false) => {
      const button = document.createElement("button");
      button.type = "button"; button.className = primary ? "primary" : "ghost"; button.textContent = label;
      button.addEventListener("click", fn); actions.appendChild(button);
    };
    const post = (suffix, body) => api(`/api/v1/project-workspaces/${encodeURIComponent(selectedDevWorkspace)}${suffix}`, { method: "POST", body });
    const show = (promise, key) => promise.then((data) => {
      $("dev-workspace-output").textContent = JSON.stringify(data[key] ?? data, null, 2);
      refreshDevelopment();
    }).catch((err) => { $("dev-workspace-output").textContent = err.message; });
    action("Grant repo read", () => show(post("/grants", { category: "repository_read" }), "grant"));
    if (workspace.source_url) {
      action("Import repository", () => show(post("/intake", { local_path: "" }), "workspace"), true);
    }
    action("Inspect", () => show(api(`/api/v1/project-workspaces/${encodeURIComponent(selectedDevWorkspace)}/inspect`), "inspection"));
    action("View diff", () => show(api(`/api/v1/project-workspaces/${encodeURIComponent(selectedDevWorkspace)}/diff`), "diff"));
    action("Grant build/test", () => show(post("/grants", { category: "build_test" }), "grant"));
    action("Run Python compile", () => show(post("/checks", { profile: "python-compile", network: false }), "check"), true);
    $("dev-workspace-output").textContent = "Actions are recorded in the workspace. Import and check actions can refuse when a required grant or sandbox runtime is missing.";
  }

  async function refreshDevGrants(workspaceId) {
    const root = $("dev-workspace-grants");
    if (!root) return;
    root.replaceChildren(emptyState("Loading task-scoped grants…"));
    try {
      const data = await api(`/api/v1/project-workspaces/${encodeURIComponent(workspaceId)}/grants`);
      const grants = data.grants || [];
      root.replaceChildren();
      if (!grants.length) {
        root.appendChild(emptyState("No task-scoped grants have been created."));
        return;
      }
      grants.forEach((grant) => {
        const row = document.createElement("article");
        row.className = "module-row";
        const detail = document.createElement("div");
        detail.className = "module-row-copy";
        const title = document.createElement("strong");
        title.textContent = grant.category;
        const expiry = Date.parse(grant.expires_at);
        const active = grant.revoked !== "yes" && Number.isFinite(expiry) && expiry > Date.now();
        const status = document.createElement("small");
        status.textContent = `${active ? "ACTIVE" : grant.revoked === "yes" ? "REVOKED" : "EXPIRED"} · expires ${grant.expires_at}`;
        detail.append(title, status);
        row.appendChild(detail);
        if (active) {
          const revoke = document.createElement("button");
          revoke.type = "button";
          revoke.className = "ghost";
          revoke.textContent = "Revoke";
          revoke.addEventListener("click", async () => {
            revoke.disabled = true;
            try {
              await api(`/api/v1/project-workspaces/${encodeURIComponent(workspaceId)}/grants/${encodeURIComponent(grant.grant_id)}/revoke`, { method: "POST" });
              await refreshDevGrants(workspaceId);
            } catch (error) {
              revoke.disabled = false;
              $("dev-workspace-output").textContent = error.message;
            }
          });
          row.appendChild(revoke);
        }
        root.appendChild(row);
      });
    } catch (error) {
      root.replaceChildren(emptyState(`Grant state unavailable: ${error.message}`));
    }
  }

  $("dev-mission").addEventListener("change", loadDevMissionTasks);
  $("dev-refresh").addEventListener("click", refreshDevelopment);
  $("dev-workspace-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const missionId = $("dev-mission").value;
    const taskId = $("dev-task").value;
    if (!missionId || !taskId) { devStatus("Choose a mission and a task first."); return; }
    try {
      const created = await api("/api/v1/project-workspaces", { method: "POST", body: {
        mission_id: missionId,
        task_id: taskId,
        source_url: $("dev-repo-url").value.trim(),
      } });
      selectedDevWorkspace = created.workspace.workspace_id;
      devStatus(`Created ${selectedDevWorkspace}. Repository code has not been imported or executed.`);
      await refreshDevelopment();
      selectDevWorkspace(created.workspace);
    } catch (err) { devStatus(`Could not create workspace: ${err.message}`); }
  });

  function workshopNote(text) {
    el.workshopDetail.textContent = text;
  }

  async function workshopPost(path, body) {
    return api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}${path}`, {
      method: "POST", body,
    });
  }

  function workshopButton(label, onClick) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost";
    button.textContent = label;
    button.addEventListener("click", onClick);
    return button;
  }

  function renderWorkshopActions() {
    el.workshopGrants.innerHTML = "";
    ["repository_read", "workspace_write", "build_test"].forEach((category) => {
      el.workshopGrants.appendChild(workshopButton(category, async () => {
        try {
          await workshopPost("/grants", { category });
          workshopNote(`Granted ${category}.`);
        } catch (err) {
          workshopNote(err.message);
        }
      }));
    });
    el.workshopGrants.appendChild(workshopButton("Inspect", async () => {
      try {
        const data = await api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}/inspect`);
        workshopNote(JSON.stringify(data.inspection, null, 2));
      } catch (err) {
        workshopNote(err.message);
      }
    }));
    el.workshopGrants.appendChild(workshopButton("Diff", async () => {
      try {
        const data = await api(`/api/v1/project-workspaces/${encodeURIComponent(workshopId)}/diff`);
        workshopNote(JSON.stringify(data.diff, null, 2));
      } catch (err) {
        workshopNote(err.message);
      }
    }));
    el.workshopGrants.appendChild(workshopButton("Check", async () => {
      try {
        const data = await workshopPost("/checks", { profile: "python-compile" });
        workshopNote(JSON.stringify(data.check, null, 2));
      } catch (err) {
        workshopNote(err.message);
      }
    }));
  }

  el.workshopForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const created = await api("/api/v1/project-workspaces", {
        method: "POST",
        body: {
          mission_id: el.workshopMission.value.trim(),
          task_id: el.workshopTask.value.trim(),
          source_url: el.workshopUrl.value.trim(),
        },
      });
      workshopId = created.workspace.workspace_id;
      workshopNote(`Workspace ${workshopId} is ${created.workspace.state}. Nothing has been cloned or run.`);
      renderWorkshopActions();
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
        row.innerHTML =
          `<span class="task-dot"></span>` +
          `<span class="agent">${escapeHtml(task.agent_id)}</span>` +
          `<span>${escapeHtml(task.objective)}</span>`;
        list.appendChild(row);
      });
      node.appendChild(list);
    }

    if (mission.summary) {
      const summary = document.createElement("div");
      summary.className = "mission-summary";
      summary.textContent = mission.summary;
      node.appendChild(summary);
    }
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
      if (!active) {
        renderAgencyRows($("agency-client-list"), [], "name", "website", "Choose or create a brand first.");
        renderAgencyRows($("agency-content-list"), [], "title", "body", "Choose or create a brand first.");
        renderAgencyRows($("agency-project-list"), [], "name", "description", "Choose or create a brand first.");
        renderAgencyRows($("agency-lead-list"), [], "title", "stage", "Choose or create a brand first.");
        renderAgencyRows($("agency-campaign-list"), [], "name", "objective", "Choose or create a brand first.");
        agencyStatus.textContent = "Create a brand workspace to begin.";
        return;
      }
      const [clients, content, projects, leads, campaigns] = await Promise.all([
        api(`/api/agency/clients?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/content/items?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/projects?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/leads?brand_id=${encodeURIComponent(active)}`),
        api(`/api/agency/campaigns?brand_id=${encodeURIComponent(active)}`),
      ]);
      renderAgencyRows($("agency-client-list"), clients.clients || [], "name", "website", "No clients in this workspace yet.");
      renderAgencyRows($("agency-content-list"), content.items || [], "title", "body", "No content drafts in this workspace yet.");
      renderAgencyRows($("agency-project-list"), projects.projects || [], "name", "description", "No projects in this workspace yet.");
      renderAgencyRows($("agency-lead-list"), leads.leads || [], "title", "stage", "No leads in this workspace yet.");
      renderAgencyRows($("agency-campaign-list"), campaigns.campaigns || [], "name", "objective", "No campaigns in this workspace yet.");
      agencyStatus.textContent = `Loaded ${brands.length} brand${brands.length === 1 ? "" : "s"}; ${clients.count} clients, ${content.count} drafts, ${(projects.projects || []).length} projects, ${(leads.leads || []).length} leads, and ${(campaigns.campaigns || []).length} campaigns in the selected workspace.`;
    } catch (error) {
      agencyStatus.textContent = `Agency workspace unavailable: ${error.message}`;
    }
  }

  $("agency-refresh").addEventListener("click", refreshAgency);
  document.querySelectorAll('[data-page-target="agency"], [data-go-page="agency"]').forEach((node) => {
    node.addEventListener("click", refreshAgency);
  });
  if (activePage === "agency") refreshAgency();
  agencyBrandSelect.addEventListener("change", refreshAgency);
  $("agency-brand-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/agency/brands", { method: "POST", body: {
        name: $("agency-brand-name").value.trim(), kind: $("agency-brand-kind").value,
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
                pushLog("error", err.message);
              }
            });
            actions.appendChild(btn);
          }
        );
        node.appendChild(actions);
        el.approvalList.appendChild(node);
      });
      el.approvals.classList.remove("hidden");
    } catch (_) { /* approvals are best-effort */ }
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
        const trust = node.untrusted_ok ? " · sandbox enabled" : " · sandbox not enabled";
        list.appendChild(moduleRow(node.name || node.node_id, `${node.platform} · ${capabilities}${trust}`, node.connected ? "ONLINE" : "OFFLINE", node.connected ? "" : "offline"));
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

  document.querySelectorAll("[data-module-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("[data-module-tab]").forEach((item) => item.classList.toggle("active", item === tab));
      const tools = tab.dataset.moduleTab === "tools";
      $("agent-list").classList.toggle("hidden", tools);
      $("tool-list").classList.toggle("hidden", !tools);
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
      const health = await fetch("/health").then((response) => response.json());
      const engines = health.engines || {};
      const active = (engines.available || []).filter((provider) => provider !== "echo");
      $("provider-live-status").textContent = active.length ? `${active.length} ENGINE${active.length > 1 ? "S" : ""} WIRED` : "ECHO FALLBACK";
      const runtime = $("provider-runtime");
      runtime.replaceChildren();
      const pip = document.createElement("span"); pip.className = "status-pip";
      const text = document.createElement("span"); text.textContent = active.length ? `Jarvis can currently route to ${active.join(" + ")}.` : "No compatible model endpoint is active yet. Save Groq/Gemini or an OpenAI-compatible endpoint and model.";
      runtime.append(pip, text);
    } catch (_) { $("provider-live-status").textContent = "STATUS UNAVAILABLE"; }
    await loadProviderKeys();
  }

  const providerPreset = $("provider-preset");
  const providerProtocol = $("provider-protocol");
  const providerKeyInput = $("provider-new-key");
  const providerShowPlain = $("provider-show-plain");
  providerPreset.addEventListener("change", () => {
    const value = providerPreset.value;
    $("provider-custom-name-wrap").classList.toggle("hidden", value !== "custom");
    const formats = { gemini: "gemini", anthropic: "anthropic", huggingface: "huggingface", kaggle: "kaggle" };
    providerProtocol.value = formats[value] || (value === "custom" ? "custom" : "openai");
  });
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
        actions.append(
          makeButton("View", async () => { try { const key = await revealProvider(item.provider); providerPreset.value = item.provider; providerPreset.dispatchEvent(new Event("change")); providerKeyInput.value = key; providerKeyInput.type = "text"; providerShowPlain.checked = true; $("provider-form-status").textContent = "Key revealed in the editor. Hide it when finished."; } catch (err) { window.alert(err.message); } }),
          makeButton("Copy", async () => { try { const key = await revealProvider(item.provider); await navigator.clipboard.writeText(key); $("provider-form-status").textContent = `${item.name} key copied to clipboard.`; } catch (_) { $("provider-form-status").textContent = "Clipboard access failed. Use View, then copy the key."; } }),
          makeButton("Clear", async () => { if (!window.confirm(`Clear the ${item.name} key?`)) return; try { await api(`/api/v1/settings/providers/${encodeURIComponent(item.provider)}`, { method: "DELETE" }); await loadProviderKeys(); } catch (err) { window.alert(err.message); } }, true),
        );
        card.append(info, toggleLabel, actions); list.appendChild(card);
      });
    } catch (err) { list.replaceChildren(emptyState(`Could not load provider keys: ${err.message}`)); }
  }

  $("provider-test").addEventListener("click", async () => {
    const preset = providerPreset.value;
    const name = preset === "custom" ? $("provider-custom-name").value.trim() : providerPreset.selectedOptions[0].textContent;
    const provider = preset === "custom" ? providerSlug(name) : preset;
    if (!provider || !providerKeyInput.value.trim()) { $("provider-form-status").textContent = "Enter an API key before testing."; return; }
    const button = $("provider-test"); button.disabled = true; button.textContent = "Testing…";
    try {
      const result = await api("/api/v1/settings/providers/test", { method: "POST", body: {
        provider, name, api_key: providerKeyInput.value, endpoint: $("provider-endpoint").value.trim(),
        model: $("provider-model").value.trim(), protocol: providerProtocol.value,
      }});
      $("provider-form-status").textContent = result.message;
      $("provider-form-status").style.color = result.ok ? "var(--good)" : "var(--warn)";
    } catch (err) { $("provider-form-status").textContent = err.message; }
    finally { button.disabled = false; button.textContent = "Test key"; }
  });

  $("provider-key-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const preset = providerPreset.value;
    const name = preset === "custom" ? $("provider-custom-name").value.trim() : providerPreset.selectedOptions[0].textContent;
    const provider = preset === "custom" ? providerSlug(name) : preset;
    if (!provider || !providerKeyInput.value.trim()) { $("provider-form-status").textContent = "Choose a provider and enter its API key."; return; }
    const button = event.submitter || $("provider-key-form").querySelector("button[type=submit]"); button.disabled = true; button.textContent = "Saving…";
    try {
      await api("/api/v1/settings/providers", { method: "PUT", body: {
        provider, name, api_key: providerKeyInput.value, endpoint: $("provider-endpoint").value.trim(),
        model: $("provider-model").value.trim(), protocol: providerProtocol.value,
      }});
      providerKeyInput.value = ""; $("provider-form-status").textContent = `${name} saved.`;
      await loadProviderKeys();
    } catch (err) { $("provider-form-status").textContent = err.message; }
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
  async function loadTodos() {
    try {
      const [summary, nextData, listData] = await Promise.all([
        api("/api/v1/todos/summary"),
        api("/api/v1/todos/next"),
        api("/api/v1/todos?active_only=true"),
      ]);
      el.todoVerdict.textContent = summary.verdict || "";
      if (nextData.todo) {
        const t = nextData.todo;
        el.todoNext.classList.remove("hidden");
        el.todoNext.innerHTML =
          `<strong>${escapeHtml(t.title)}</strong>` +
          `<span class="hint"> · ${escapeHtml(t.track)} · ${escapeHtml(t.status)}</span>`;
      } else {
        el.todoNext.classList.add("hidden");
      }
      el.todoList.innerHTML = "";
      (listData.todos || []).slice(0, 20).forEach((todo) => {
        const row = document.createElement("div");
        row.className = "todo-row";
        row.innerHTML =
          `<span>${escapeHtml(todo.title)}</span>` +
          `<span class="hint">${escapeHtml(todo.track)}</span>` +
          `<button type="button" class="ghost" data-done="${escapeHtml(todo.todo_id)}">Done</button>`;
        row.querySelector("button")?.addEventListener("click", async () => {
          await api(`/api/v1/todos/${encodeURIComponent(todo.todo_id)}`, {
            method: "PATCH",
            body: { status: "done" },
          });
          loadTodos();
        });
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
    try {
      await api("/api/v1/todos", { method: "POST", body: { title, track: "jarvis" } });
      el.todoTitle.value = "";
      loadTodos();
    } catch (err) {
      pushLog("error", err.message);
    }
  });

  // --------------------------------------------------------------- memory

  const SCOPES = ["all", "user", "project", "mission"];
  let memoryScope = "all";
  let memoryQuery = "";

  function renderScopeChips() {
    el.memoryScopes.innerHTML = "";
    SCOPES.forEach((scope) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `scope-chip${scope === memoryScope ? " active" : ""}`;
      btn.textContent = scope;
      btn.addEventListener("click", () => {
        memoryScope = scope;
        renderScopeChips();
        loadMemory();
      });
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
    } catch (err) {
      pushLog("error", `Memory load failed: ${err.message}`);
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
        value.contentEditable = "false";
        edit.textContent = "edit";
        try {
          await api(`/api/v1/memory/${encodeURIComponent(entry.entry_id)}`, {
            method: "PUT", body: { value: value.textContent.trim() },
          });
          pushLog("system", `Memory updated: ${entry.mem_key}`);
          loadMemory();
        } catch (err) {
          pushLog("error", err.message);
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
    current.addEventListener("close", () => {
      if (socketHeartbeat) window.clearInterval(socketHeartbeat);
      socketHeartbeat = null;
      if (socket === current) socket = null;
      if (!keepSocket) return;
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
    } catch (_) { /* stats are decorative */ }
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
        fetch("/health").then((r) => r.json()),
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
      }

      el.subtitle.textContent = "Jarvis is listening.";
      keepSocket = true;
      connectSocket();
      loadTrend();
      refreshStats();
      refreshChatHistory();
      if (reused) loadSessionTurns(sessionId);
      refreshMissions();
      renderScopeChips();
      loadMemory();
      loadTodos();
      refreshFleet();
      refreshDevices();
      refreshAdapters();
      refreshAgents();
      refreshTools();
      refreshUsage();
      refreshProviderStatus();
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
    // Probe auth: the loopback dev exception lets anyone through, in which
    // case the lock screen would be pointless friction.
    try {
      await api("/api/v1/greeting");
      el.app.classList.remove("hidden");
      await boot();
    } catch (err) {
      if (err.unauthorized) {
        clearToken();
        showLock();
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
