/* Memory review desk. Every write goes through the passcode-gated
 * /api/v1/memory/candidates routes the PWA already uses; this page adds no
 * endpoint and never accepts anything on the owner's behalf. */
"use strict";

(function () {
  const TOKEN_KEY = "jarvis.token";
  const STATUS = { proposed: "Proposed", accepted: "Accepted", rejected: "Rejected", corrected: "Corrected" };
  const $ = (id) => document.getElementById(id);

  let token = localStorage.getItem(TOKEN_KEY) || "";
  let queue = [];
  let coverage = { labels: {}, claims: {}, conflicts: [] };
  let view = { q: "", status: "open", origin: "", cat: "", tab: "queue" };
  const saves = new Map();

  function toast(msg, bad) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.toggle("bad", !!bad);
    el.classList.add("on");
    clearTimeout(el._h);
    el._h = setTimeout(() => el.classList.remove("on"), 2800);
  }

  function lock() {
    token = "";
    localStorage.removeItem(TOKEN_KEY);
    $("app").hidden = true;
    $("login").hidden = false;
    $("where").textContent = "locked";
  }

  async function api(path, opts) {
    const { method = "GET", body } = opts || {};
    const res = await fetch(path, {
      method,
      headers: Object.assign({ "Content-Type": "application/json" }, token ? { Authorization: "Bearer " + token } : {}),
      body: body ? JSON.stringify(body) : undefined,
    });
    if (res.status === 401) { lock(); throw new Error("Session expired — unlock again."); }
    if (!res.ok) {
      let detail = "Request failed (" + res.status + ")";
      try {
        const data = await res.json();
        if (data.detail) detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      } catch (_) { /* non-JSON error body */ }
      throw new Error(detail);
    }
    return res.json();
  }

  function esc(text) {
    return String(text == null ? "" : text).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  }

  // Labels that arrived with the proposal (profile-map:origin:Fid | category=…) are
  // the only place an imported row records where it came from, so read them back.
  function labelOf(c) { return (coverage.labels && coverage.labels[c.value]) || null; }
  function grab(c, key, re) {
    const l = labelOf(c);
    if (l && l[key]) return String(l[key]);
    const m = re.exec(c.rationale || "");
    return m ? m[1] : "";
  }
  const catOf = (c) => grab(c, "category", /category=([a-z]+)/);
  const fidOf = (c) => grab(c, "fid", /profile-map:[a-z]+:(F\d+)/);
  const originOf = (c) => grab(c, "origin", /profile-map:([a-z]+):/);
  function sourceOf(c) {
    const l = labelOf(c);
    if (l && l.source) return l.source;
    const m = /claude-import:[^:]*:([0-9a-f-]{36}):/.exec(c.rationale || "");
    return m ? "chat:" + m[1].slice(0, 8) : (c.rationale || "").split(" | ")[0];
  }
  function matches(c) {
    const st = c.status || "proposed";
    if (view.status === "open" ? (st !== "proposed") : (view.status && view.status !== st)) return false;
    if (view.origin && originOf(c) !== view.origin) return false;
    if (view.cat && catOf(c) !== view.cat) return false;
    if (view.q) {
      const hay = [c.value, c.rationale, catOf(c), sourceOf(c), c.candidate_id].join(" ").toLowerCase();
      if (!hay.includes(view.q.toLowerCase())) return false;
    }
    return true;
  }

  function renderStats() {
    const by = (s) => queue.filter((c) => (c.status || "proposed") === s).length;
    const open = by("proposed");
    const priv = queue.filter((c) => c.sensitivity === "private").length;
    const facts = Object.keys(coverage.labels || {}).length;
    const cells = [["In queue", queue.length], ["Still open", open], ["Accepted", by("accepted")],
                   ["Rejected", by("rejected")], ["Private", priv], ["Facts mapped", facts]];
    $("stats").innerHTML = cells.map(([k, v]) =>
      '<div class="stat"><b>' + v + '</b><span>' + esc(k) + '</span></div>').join("");
  }

  function renderChips() {
    const origins = ["", "claude", "website", "github"];
    $("chips").innerHTML = origins.map((o) =>
      '<button type="button" class="chip' + (view.origin === o ? " on" : "") + '" data-origin="' + o + '">' +
      (o || "all origins") + '</button>').join("");
    Array.prototype.forEach.call($("chips").querySelectorAll("button"), (b) => {
      b.addEventListener("click", () => {
        view.origin = b.dataset.origin;
        $("s-origin").value = view.origin;
        renderChips();
        renderRows();
      });
    });
  }

  function rowHtml(c) {
    const st = c.status || "proposed";
    const l = labelOf(c);
    const tags = [
      catOf(c) ? '<span class="tag cat">' + esc(catOf(c)) + '</span>' : "",
      c.sensitivity === "private" ? '<span class="tag pri">private</span>' : "",
      fidOf(c) ? '<span class="tag">' + esc(fidOf(c)) + '</span>' : "",
      originOf(c) ? '<span class="tag">' + esc(originOf(c)) + '</span>' : "",
      l && l.status && l.status !== "covered" ? '<span class="tag">' + esc(l.status) + '</span>' : "",
      '<span class="tag">conf ' + (c.confidence || 0).toFixed(2) + '</span>',
    ].join("");
    return '<tr class="' + (st === "proposed" ? "" : "done") + '" data-id="' + esc(c.candidate_id) + '">' +
      '<td><span class="val" contenteditable="true" data-id="' + esc(c.candidate_id) + '">' + esc(c.value) + '</span>' +
      '<div class="meta">' + esc(c.candidate_id) + ' · ' + esc(String(c.created_at || "").slice(0, 10)) + '</div></td>' +
      '<td><span class="tag st">' + esc(STATUS[st] || st) + '</span>' + tags + '</td>' +
      '<td class="meta">' + esc(sourceOf(c)) + '</td>' +
      '<td><div class="acts">' +
        '<button type="button" class="act sv" data-act="accept" data-id="' + esc(c.candidate_id) + '">Accept</button>' +
        '<button type="button" class="act" data-act="reject" data-id="' + esc(c.candidate_id) + '">Reject</button>' +
        '<button type="button" class="act sd" data-act="delete" data-id="' + esc(c.candidate_id) + '">Delete</button>' +
      '</div></td></tr>';
  }

  function renderRows() {
    const rows = queue.filter(matches);
    $("empty").hidden = rows.length > 0;
    $("rows").innerHTML = rows.map(rowHtml).join("");
    Array.prototype.forEach.call($("rows").querySelectorAll(".val"), (el) => {
      el.addEventListener("input", () => {
        clearTimeout(saves.get(el.dataset.id));
        saves.set(el.dataset.id, setTimeout(() => flush(el), 900));
      });
      el.addEventListener("blur", () => flush(el));
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); el.blur(); }
      });
    });
    Array.prototype.forEach.call($("rows").querySelectorAll("button.act"), (b) => {
      b.addEventListener("click", () => act(b.dataset.act, b.dataset.id));
    });
  }

  async function flush(el) {
    clearTimeout(saves.get(el.dataset.id));
    saves.delete(el.dataset.id);
    const c = queue.find((x) => x.candidate_id === el.dataset.id);
    if (!c) return;
    const next = el.innerText.trim();
    if (!next || next === c.value) return;
    try {
      const r = await api("/api/v1/memory/candidates/" + c.candidate_id + "/correct", { method: "POST", body: { value: next } });
      c.value = r.candidate.value;
      c.status = r.candidate.status;
      toast("Saved your wording — still a proposal until you accept it.");
      renderStats();
    } catch (err) { toast(err.message, true); }
  }

  async function act(kind, id) {
    const c = queue.find((x) => x.candidate_id === id);
    if (!c) return;
    if (kind === "delete") {
      if (!window.confirm("Delete this proposal permanently?\n\n" + c.value.slice(0, 180))) return;
      try {
        await api("/api/v1/memory/candidates/" + id, { method: "DELETE" });
        queue = queue.filter((x) => x.candidate_id !== id);
        toast("Deleted.");
        render();
      } catch (err) { toast(err.message, true); }
      return;
    }
    try {
      const r = await api("/api/v1/memory/candidates/" + id + "/" + kind, { method: "POST" });
      c.status = r.candidate.status;
      toast(kind === "accept" ? "Accepted — this is now long-term memory." : "Rejected — it will not be remembered.");
      render();
    } catch (err) { toast(err.message, true); }
  }
  function renderFacts() {
    const labels = coverage.labels || {};
    const held = new Map();
    queue.forEach((c) => {
      const fid = fidOf(c);
      if (fid && !held.has(fid)) held.set(fid, c);
    });
    $("facts").innerHTML = Object.keys(labels).map((value) => {
      const l = labels[value];
      const hit = held.get(l.fid);
      const where = hit ? (STATUS[hit.status || "proposed"] || hit.status) : (l.status === "covered" ? "already in memory" : l.status);
      return '<tr><td>' + esc(value) + '</td><td><span class="tag cat">' + esc(l.category) + '</span></td>' +
        '<td class="meta">' + esc(l.origin) + '</td><td class="meta">' + esc(where) + '</td></tr>';
    }).join("");
  }

  function renderClaims() {
    $("claims").innerHTML = Object.keys(coverage.claims || {}).map((id) => {
      const c = coverage.claims[id];
      return '<tr><td>' + esc(c.text) + '</td><td class="meta">' + esc(c.section) + '</td>' +
        '<td class="meta">' + esc(c.verdict) + '</td></tr>';
    }).join("");
  }

  function renderConflicts() {
    const list = coverage.conflicts || [];
    $("conflicts").innerHTML = list.map((f) => '<div class="panel"><h3>' + esc(f.title) + '</h3>' +
      '<ul class="cflist">' + f.options.map((o) =>
        '<li><code>' + esc(o.source) + '</code>' + esc(o.text) + '</li>').join("") + '</ul></div>').join("");
  }

  function render() {
    renderStats();
    renderChips();
    renderRows();
    renderFacts();
    renderClaims();
    renderConflicts();
  }

  function switchTab(name) {
    view.tab = name;
    ["queue", "coverage", "claims", "conflicts"].forEach((t) => { $("tab-" + t).hidden = t !== name; });
    Array.prototype.forEach.call($("tabs").querySelectorAll("button"), (b) => {
      b.classList.toggle("on", b.dataset.tab === name);
    });
  }

  function bind() {
    $("q").addEventListener("input", (e) => { view.q = e.target.value.trim(); renderRows(); });
    $("s-status").addEventListener("change", (e) => { view.status = e.target.value; renderRows(); });
    $("s-origin").addEventListener("change", (e) => { view.origin = e.target.value; renderChips(); renderRows(); });
    $("s-cat").addEventListener("change", (e) => { view.cat = e.target.value; renderRows(); });
    $("refresh").addEventListener("click", () => load().catch((e) => toast(e.message, true)));
    Array.prototype.forEach.call($("tabs").querySelectorAll("button"), (b) => {
      b.addEventListener("click", () => switchTab(b.dataset.tab));
    });
  }

  function fillCategories() {
    const cats = [];
    queue.forEach((c) => { const k = catOf(c); if (k && cats.indexOf(k) < 0) cats.push(k); });
    const sel = $("s-cat");
    cats.sort().forEach((k) => {
      const o = document.createElement("option");
      o.value = k;
      o.textContent = k;
      sel.appendChild(o);
    });
  }

  async function load() {
    const meta = fetch("/static/queue.json").then((r) => (r.ok ? r.json() : coverage)).catch(() => coverage);
    const live = await api("/api/v1/memory/candidates?limit=200");
    queue = live.candidates || [];
    coverage = await meta;
    if ($("s-cat").options.length <= 1) fillCategories();
    $("where").textContent = queue.length + " proposals in the queue";
    render();
  }

  $("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("login-err").textContent = "";
    try {
      const res = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ passcode: $("login-pass").value }),
      });
      if (!res.ok) {
        $("login-err").textContent = res.status === 429 ? "Too many attempts — wait a minute." : "Wrong passcode.";
        return;
      }
      const data = await res.json();
      token = data.token;
      localStorage.setItem(TOKEN_KEY, token);
      $("login-pass").value = "";
      $("login").hidden = true;
      $("app").hidden = false;
      bind();
      load().catch((err) => toast(err.message, true));
    } catch (_) {
      $("login-err").textContent = "Cannot reach the Jarvis API.";
    }
  });

  if (token) {
    $("app").hidden = false;
    bind();
    load().catch((err) => toast(err.message, true));
  } else {
    $("login").hidden = false;
  }
})();