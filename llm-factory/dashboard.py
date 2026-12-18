"""Real-time local status dashboard for Dhruv-LLM Kaggle & Hugging Face pipeline.

Run:
    /Users/dhruv/personal/dhruv-ai/.venv/bin/python llm-factory/dashboard.py
Then open http://127.0.0.1:8787
"""

from __future__ import annotations

import csv
import io
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

PORT = int(os.environ.get("DASHBOARD_PORT", "8787"))
VENV_BIN = Path(sys.executable).parent
KAGGLE_BIN = VENV_BIN / "kaggle"
HF_BIN = (VENV_BIN / "hf") if (VENV_BIN / "hf").exists() else (Path.home() / ".local" / "bin" / "hf")

_CACHE: dict[str, Any] = {"updated_at": 0.0, "data": None}


def _run_cmd(cmd: list[str], timeout: int = 12) -> tuple[int, str]:
    env = os.environ.copy()
    env["PATH"] = f"{VENV_BIN}:{Path.home() / '.local' / 'bin'}:{env.get('PATH', '')}"
    try:
        proc = subprocess.run(  # noqa: S603
            cmd, capture_output=True, text=True, timeout=timeout, env=env, check=False
        )
        return proc.returncode, (proc.stdout or proc.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def _kaggle_run_times() -> dict[str, datetime]:
    """Fetch exact UTC start timestamps from `kaggle kernels list --mine --csv`."""
    code, out = _run_cmd([str(KAGGLE_BIN), "kernels", "list", "--mine", "--csv"])
    times: dict[str, datetime] = {}
    if code != 0 or not out:
        return times
    for row in csv.DictReader(io.StringIO(out)):
        ref = (row.get("ref") or "").strip()
        raw_ts = (row.get("lastRunTime") or "").strip()
        if not ref or not raw_ts:
            continue
        try:
            dt = datetime.fromisoformat(raw_ts).replace(tzinfo=UTC)
            times[ref] = dt
        except ValueError:
            continue
    return times


def _kaggle_status(slug: str, est_minutes: int, start_dt: datetime | None) -> dict[str, Any]:
    code, out = _run_cmd([str(KAGGLE_BIN), "kernels", "status", slug])
    status = "UNKNOWN"
    if "RUNNING" in out:
        status = "RUNNING"
    elif "QUEUED" in out:
        status = "QUEUED"
    elif "COMPLETE" in out:
        status = "COMPLETE"
    elif "CANCEL" in out:
        status = "CANCELLED"
    elif "Permission 'kernels.get' was denied" in out or "Authentication required" in out:
        status = "AUTH_EXPIRED"
        out = "Kaggle CLI OAuth session expired (refresh ~/.kaggle/access_token or re-run `kaggle auth login`)"
    elif "ERROR" in out or code != 0:
        status = "ERROR"

    elapsed_min = 0.0
    if start_dt is not None:
        elapsed_min = max(0.0, (datetime.now(UTC) - start_dt).total_seconds() / 60.0)

    if status == "COMPLETE":
        pct = 100
    elif status == "RUNNING" and est_minutes > 0:
        pct = max(2, min(95, round((elapsed_min / est_minutes) * 100)))
    elif status == "QUEUED":
        pct = 1
    else:
        pct = 0

    return {
        "slug": slug,
        "status": status,
        "raw": out,
        "url": f"https://www.kaggle.com/code/{slug}",
        "elapsed_min": round(elapsed_min, 1),
        "est_minutes": est_minutes,
        "progress_pct": pct,
    }


def _hf_space_status(space_id: str) -> dict[str, Any]:
    code, out = _run_cmd([str(HF_BIN), "spaces", "info", space_id, "--expand", "runtime", "--format", "json"])
    if code == 0 and out.startswith("{"):
        try:
            d = json.loads(out)
            rt = d.get("runtime") or {}
            return {
                "id": space_id,
                "stage": rt.get("stage", "UNKNOWN"),
                "hardware": rt.get("hardware", "unknown"),
                "url": f"https://huggingface.co/spaces/{space_id}",
            }
        except json.JSONDecodeError:
            pass
    return {"id": space_id, "stage": "ERROR", "hardware": "unknown", "url": f"https://huggingface.co/spaces/{space_id}"}


def _hf_model_exists(model_id: str) -> bool:
    code, out = _run_cmd([str(HF_BIN), "models", "info", model_id, "--format", "json"])
    if code != 0 or not out.startswith("{"):
        return False
    try:
        info = json.loads(out)
        siblings = info.get("siblings") or []
        return any(
            str(s.get("rfilename", "")).endswith((".safetensors", ".gguf", ".bin"))
            for s in siblings
        )
    except json.JSONDecodeError:
        return False


def collect_status() -> dict[str, Any]:
    now = time.time()
    if _CACHE["data"] is not None and now - _CACHE["updated_at"] < 10:
        return _CACHE["data"]

    run_times = _kaggle_run_times()
    k_a = {
        **_kaggle_status(
            "dhruvparekhdp/dhruv-track-a-scratch",
            est_minutes=150,
            start_dt=run_times.get("dhruvparekhdp/dhruv-track-a-scratch"),
        ),
        "label": "Track A: 45M Scratch LLM",
        "eta": "~2-3 hrs",
    }
    k_a_v2 = {
        **_kaggle_status(
            "dhruvparekhdp/dhruv-track-a-v2",
            est_minutes=12,
            start_dt=run_times.get("dhruvparekhdp/dhruv-track-a-v2"),
        ),
        "label": "Track A v2: Nursery-Class 5 (>=90%)",
        "eta": "~10-15 min",
    }
    k_b = {
        **_kaggle_status(
            "dhruvparekhdp/dhruv-track-b-teacher",
            est_minutes=60,
            start_dt=run_times.get("dhruvparekhdp/dhruv-track-b-teacher"),
        ),
        "label": "Track B: Qwen3-14B Teacher (batched)",
        "eta": "~45-60 min",
    }
    space = _hf_space_status("dhruvdp/dhruv-ai")
    model_ready = _hf_model_exists("dhruvdp/dhruv-ai-qwen35-9b")

    # Overall pipeline percentage
    # 1: Space/Data (25%), 2: Track A v1+v2 (15%), 3: Track B (25%), 4: Colab (25%), 5: Exam/Deploy (10%)
    overall_pct = 25
    overall_pct += round(0.08 * k_a["progress_pct"] + 0.07 * k_a_v2["progress_pct"])
    overall_pct += round(0.25 * k_b["progress_pct"])
    if model_ready:
        overall_pct += 25

    payload = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "overall_pct": min(100, overall_pct),
        "kaggle": [k_a, k_a_v2, k_b],
        "huggingface": {
            "dataset": {
                "id": "dhruvdp/dhruv-llm-data",
                "rows": 1558,
                "url": "https://huggingface.co/datasets/dhruvdp/dhruv-llm-data",
            },
            "space": space,
            "finetuned_model": {
                "id": "dhruvdp/dhruv-ai-qwen35-9b",
                "ready": model_ready,
                "url": "https://huggingface.co/dhruvdp/dhruv-ai-qwen35-9b",
            },
        },
    }
    _CACHE["updated_at"] = now
    _CACHE["data"] = payload
    return payload


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Dhruv-LLM Live Training Dashboard</title>
<style>
  :root {
    --bg:#0b0f17; --card:#121826; --border:#233048; --text:#e6edf7;
    --muted:#8b9bb4; --green:#22c55e; --amber:#f59e0b; --blue:#3b82f6; --red:#ef4444;
  }
  * { box-sizing: border-box; }
  body {
    margin:0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background:var(--bg); color:var(--text); padding:28px;
  }
  .wrap { max-width: 980px; margin: 0 auto; }
  h1 { margin:0 0 6px; font-size: 24px; }
  .sub { color:var(--muted); margin-bottom:18px; font-size:14px; }
  .grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap:16px; margin-bottom:20px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:18px; }
  .card h2 {
    margin:0 0 8px; font-size:16px; display:flex;
    justify-content:space-between; align-items:center; gap:8px;
  }
  .badge { font-size:11px; font-weight:700; padding:4px 9px; border-radius:999px; text-transform:uppercase; }
  .RUNNING { background:rgba(34,197,94,.16); color:var(--green); border:1px solid rgba(34,197,94,.4); }
  .QUEUED, .AUTH_EXPIRED { background:rgba(245,158,11,.16); color:var(--amber); border:1px solid rgba(245,158,11,.4); }
  .COMPLETE { background:rgba(59,130,246,.16); color:var(--blue); border:1px solid rgba(59,130,246,.4); }
  .ERROR { background:rgba(239,68,68,.16); color:var(--red); border:1px solid rgba(239,68,68,.4); }
  .meta { color:var(--muted); font-size:13px; line-height:1.6; }
  a { color:#60a5fa; text-decoration:none; }
  a:hover { text-decoration:underline; }
  .bar { display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; }
  button {
    background:#1d4ed8; color:#fff; border:none; border-radius:8px;
    padding:8px 14px; cursor:pointer; font-weight:600;
  }
  .pwrap {
    margin-top:10px; background:#1c2538; border-radius:999px; height:10px; overflow:hidden;
    border:1px solid #2b3a55;
  }
  .pfill {
    height:100%; border-radius:999px; transition: width 0.5s ease;
    background: linear-gradient(90deg, #2563eb, #22c55e);
  }
  .pfill.err { background: linear-gradient(90deg, #dc2626, #ef4444); }
  .pfill.pending { background: linear-gradient(90deg, #b45309, #f59e0b); }
  .plabel { display:flex; justify-content:space-between; font-size:12px; color:#cbd5e1; margin-top:6px; }
  .overall { margin-bottom:18px; }
</style>
</head>
<body>
<div class="wrap">
  <div class="bar">
    <div>
      <h1>Dhruv-LLM Live Pipeline Dashboard</h1>
      <div class="sub" id="updated">Loading live status...</div>
    </div>
    <button onclick="refresh()">Refresh Now</button>
  </div>

  <div class="card overall">
    <h2><span>Overall Blueprint Progress</span><span class="badge RUNNING" id="overall-badge">0%</span></h2>
    <div class="pwrap"><div class="pfill" id="overall-fill" style="width:0%"></div></div>
    <div class="plabel">
      <span>Phase 1 Dataset &amp; HF Space Done &rarr; Phase 2/3 Kaggle Running &rarr; Colab Stage 3 Ready</span>
      <span id="overall-txt">0%</span>
    </div>
  </div>

  <div class="grid" id="cards"></div>

  <div class="card" style="margin-bottom:18px;">
    <h2><span>Chat with DhruvScratchLLM (Track A v7 — 33.77M Scratch)</span><span class="badge COMPLETE">LIVE ON EC2</span></h2>
    <div class="meta" style="margin-bottom:10px;">
      Test Nursery&ndash;Class 5 reasoning &amp; &lt;think&gt; traces directly on EC2 CPU:
      <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:8px;">
        <button style="padding:5px 10px;font-size:12px;" onclick="quickAsk('What is 12 + 15?')">What is 12 + 15?</button>
        <button style="padding:5px 10px;font-size:12px;" onclick="quickAsk(&quot;Fix the grammar in this sentence: 'she go to school every day'.&quot;)">Grammar Fix</button>
        <button style="padding:5px 10px;font-size:12px;" onclick="quickAsk('Why does a green plant need both sunlight and water to stay alive? Think and explain in your own words.')">Plants &amp; Sunlight</button>
        <button style="padding:5px 10px;font-size:12px;" onclick="quickAsk('Why should you never share your home address or passwords with strangers on the internet? Think and explain in your own words.')">Internet Safety</button>
        <label style="display:inline-flex;align-items:center;gap:5px;font-size:12px;color:#cbd5e1;margin-left:auto;cursor:pointer;">
          <input id="tts-toggle" type="checkbox" checked /> Auto-Speak Replies
        </label>
      </div>
    </div>
    <div id="chat-log" style="max-height:360px; overflow-y:auto; background:#0b0f17; border:1px solid #222c42; border-radius:10px; padding:12px; margin-bottom:10px; font-size:13px; line-height:1.5;">
      <div style="color:#64748b;">Ask a question below to test DhruvScratchLLM v7 live...</div>
    </div>
    <div style="display:flex; gap:8px; align-items:center;">
      <input id="chat-in" type="text" placeholder="Ask or click Mic to speak (e.g. What is 12 + 15?)" style="flex:1; background:#0b0f17; color:#e6edf3; border:1px solid #2b3a55; border-radius:8px; padding:10px 12px; font-size:14px;" onkeydown="if(event.key==='Enter') sendChat()" />
      <button id="mic-btn" type="button" onclick="toggleMic()" title="Speak prompt" style="background:#1e293b;border:1px solid #334155;">&#127908; Mic</button>
      <button id="chat-btn" onclick="sendChat()">Send</button>
    </div>
  </div>

  <div class="card">
    <h2>Next Step: Colab Stage 3 Launcher</h2>
    <div class="meta">
      Wait for <code>dhruv-track-b-teacher</code> (<code>teacher_traces.jsonl</code>)
      or train directly on <code>dhruvdp/dhruv-llm-data</code> (1,889 clean rows, 998 &lt;think&gt; turns) on
      <a href="https://colab.research.google.com" target="_blank">Google Colab T4</a>.
    </div>
  </div>
</div>
<script>
function fmtMins(m) {
  if (m < 60) return Math.round(m) + 'm';
  const h = Math.floor(m / 60);
  const rem = Math.round(m % 60);
  return h + 'h ' + rem + 'm';
}
async function refresh() {
  const res = await fetch('api/status');
  const d = await res.json();
  document.getElementById('updated').textContent = 'Last checked: ' + d.timestamp + ' (auto-refresh every 15s)';
  document.getElementById('overall-badge').textContent = d.overall_pct + '%';
  document.getElementById('overall-fill').style.width = d.overall_pct + '%';
  document.getElementById('overall-txt').textContent = d.overall_pct + '% overall';

  const cards = [];
  for (const k of d.kaggle) {
    const fillCls = k.status === 'ERROR'
      ? 'pfill err'
      : ((k.status === 'QUEUED' || k.status === 'AUTH_EXPIRED') ? 'pfill pending' : 'pfill');
    cards.push(`
      <div class="card">
        <h2><span>${k.label}</span><span class="badge ${k.status}">${k.status}</span></h2>
        <div class="meta">
          Kernel: <a href="${k.url}" target="_blank">${k.slug}</a><br/>
          GPU: Kaggle 2x T4 | Est. ETA: <b>${k.eta}</b><br/>
          Detail: <code>${k.raw}</code>
        </div>
        <div class="pwrap"><div class="${fillCls}" style="width:${k.progress_pct}%"></div></div>
        <div class="plabel">
          <span>Elapsed: ${fmtMins(k.elapsed_min)} / ~${fmtMins(k.est_minutes)}</span>
          <b>${k.progress_pct}%</b>
        </div>
      </div>
    `);
  }
  const sp = d.huggingface.space;
  const spClass = sp.stage === 'RUNNING' ? 'RUNNING' : 'QUEUED';
  const spPct = sp.stage === 'RUNNING' ? 100 : 30;
  const ds = d.huggingface.dataset;
  cards.push(`
    <div class="card">
      <h2><span>HF Private Space</span><span class="badge ${spClass}">${sp.stage}</span></h2>
      <div class="meta">
        Space: <a href="${sp.url}" target="_blank">${sp.id}</a><br/>
        Hardware: <b>${sp.hardware}</b><br/>
        Dataset: <a href="${ds.url}" target="_blank">${ds.id}</a> (${ds.rows} rows)
      </div>
      <div class="pwrap"><div class="pfill" style="width:${spPct}%"></div></div>
      <div class="plabel"><span>Endpoint Ready</span><b>${spPct}%</b></div>
    </div>
  `);
  const fm = d.huggingface.finetuned_model;
  const fmBadge = fm.ready ? 'COMPLETE' : 'QUEUED';
  const fmText = fm.ready ? 'PUBLISHED' : 'PENDING';
  const fmPct = fm.ready ? 100 : 0;
  cards.push(`
    <div class="card">
      <h2><span>Colab Qwen3.5-9B Target</span><span class="badge ${fmBadge}">${fmText}</span></h2>
      <div class="meta">
        Model repo: <a href="${fm.url}" target="_blank">${fm.id}</a><br/>
        Status: ${fm.ready ? 'Weights pushed from Colab!' : 'Waiting for Colab Stage 3 run'}
      </div>
      <div class="pwrap"><div class="pfill ${fm.ready ? '' : 'pending'}" style="width:${fmPct}%"></div></div>
      <div class="plabel"><span>Colab T4 QLoRA + GGUF</span><b>${fmPct}%</b></div>
    </div>
  `);
  document.getElementById('cards').innerHTML = cards.join('');
}
function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
function speakText(text) {
  if (!('speechSynthesis' in window) || !text) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.rate = 0.98;
  u.lang = 'en-IN';
  window.speechSynthesis.speak(u);
}
let _recog = null;
function toggleMic() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const mb = document.getElementById('mic-btn');
  if (!SR) { alert('Speech recognition not supported in this browser.'); return; }
  if (_recog) { _recog.stop(); _recog = null; mb.innerHTML = '&#127908; Mic'; return; }
  _recog = new SR();
  _recog.lang = 'en-IN';
  _recog.interimResults = false;
  mb.textContent = 'Listening...';
  _recog.onresult = (ev) => {
    const t = ev.results[0][0].transcript;
    document.getElementById('chat-in').value = t;
    mb.innerHTML = '&#127908; Mic';
    _recog = null;
    sendChat();
  };
  _recog.onerror = () => { mb.innerHTML = '&#127908; Mic'; _recog = null; };
  _recog.onend = () => { mb.innerHTML = '&#127908; Mic'; _recog = null; };
  _recog.start();
}
function quickAsk(q) {
  document.getElementById('chat-in').value = q;
  sendChat();
}
async function sendChat() {
  const inp = document.getElementById('chat-in');
  const btn = document.getElementById('chat-btn');
  const log = document.getElementById('chat-log');
  const prompt = inp.value.trim();
  if (!prompt) return;
  if (log.children.length === 1 && log.textContent.includes('Ask a question below')) log.innerHTML = '';
  log.innerHTML += `<div style="margin-bottom:8px;"><b style="color:#60a5fa;">You:</b> ${esc(prompt)}</div>`;
  inp.value = '';
  btn.disabled = true;
  btn.textContent = 'Thinking...';
  const msgId = 'm_' + Date.now();
  log.innerHTML += `<div id="${msgId}" style="margin-bottom:12px; padding:8px 10px; background:#121826; border-radius:8px; border:1px solid #222c42;"><i>Generating on EC2 CPU...</i></div>`;
  log.scrollTop = log.scrollHeight;
  try {
    const res = await fetch('api/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({prompt, temperature: 0.15, max_new_tokens: 140})
    });
    const d = await res.json();
    const el = document.getElementById(msgId);
    if (!res.ok) {
      el.innerHTML = `<span style="color:#fca5a5;">Error: ${esc(d.error || res.statusText)}</span>`;
    } else {
      const answerText = d.answer || d.raw || '';
      const thinkHtml = d.think
        ? `<details style="margin-bottom:6px; color:#94a3b8; font-size:12px;"><summary style="cursor:pointer; color:#a5b4fc;">&lt;think&gt; reasoning (${d.latency_ms} ms)</summary><div style="margin-top:4px; white-space:pre-wrap;">${esc(d.think)}</div></details>`
        : `<div style="font-size:11px; color:#64748b; margin-bottom:4px;">${d.latency_ms} ms</div>`;
      const spkId = 'spk_' + Date.now();
      el.innerHTML = `${thinkHtml}<div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;"><div><b style="color:#4ade80;">DhruvScratchLLM:</b> <span style="white-space:pre-wrap;">${esc(answerText)}</span></div><button id="${spkId}" style="padding:3px 8px;font-size:11px;background:#1e293b;border:1px solid #334155;" title="Speak reply">&#128266;</button></div>`;
      document.getElementById(spkId).onclick = () => speakText(answerText);
      if (document.getElementById('tts-toggle').checked) speakText(answerText);
    }
  } catch (err) {
    document.getElementById(msgId).innerHTML = `<span style="color:#fca5a5;">Request failed: ${esc(err)}</span>`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Send';
    log.scrollTop = log.scrollHeight;
  }
}
refresh();
setInterval(refresh, 15000);
</script>
</body>
</html>
"""

_CHAT_LOCK = threading.Lock()
_CHAT_STATE: dict[str, Any] = {}


def _resolve_track_a_paths() -> tuple[Path, Path, Path]:
    here = Path(__file__).resolve().parent
    script_candidates = [here / "04_scratch_transformer.py", here / "scripts" / "04_scratch_transformer.py"]
    ckpt_candidates = [
        here / "dhruv_scratch_v2_graduated.pt",
        here / "data" / "processed" / "kaggle_outputs" / "track_a_v2_v7" / "track_a_v2" / "dhruv_scratch_v2_graduated.pt",
    ]
    tok_candidates = [
        here / "dhruv_scratch_tokenizer.json",
        here / "data" / "processed" / "kaggle_outputs" / "track_a" / "track_a" / "dhruv_scratch_tokenizer.json",
    ]
    script_p = next((p for p in script_candidates if p.exists()), script_candidates[0])
    ckpt_p = next((p for p in ckpt_candidates if p.exists()), ckpt_candidates[0])
    tok_p = next((p for p in tok_candidates if p.exists()), tok_candidates[0])
    return script_p, ckpt_p, tok_p


def _get_track_a_engine() -> dict[str, Any]:
    if _CHAT_STATE.get("ready"):
        return _CHAT_STATE
    import torch
    from tokenizers import Tokenizer

    script_p, ckpt_p, tok_p = _resolve_track_a_paths()
    if not (script_p.exists() and ckpt_p.exists() and tok_p.exists()):
        raise FileNotFoundError(f"Track A artifacts missing ({script_p}, {ckpt_p}, {tok_p})")

    spec = importlib.util.spec_from_file_location("scratch_transformer", script_p)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import {script_p}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["scratch_transformer"] = mod
    spec.loader.exec_module(mod)

    state = torch.load(ckpt_p, map_location="cpu", weights_only=True)
    emb = state["tok_emb.weight"]
    vocab_size, dim = int(emb.shape[0]), int(emb.shape[1])
    layer_ids = {int(k.split(".")[1]) for k in state if k.startswith("layers.")}
    n_layers = (max(layer_ids) + 1) if layer_ids else 8
    hidden_dim = int(state["layers.0.ffn.w1.weight"].shape[0])
    n_heads = 12 if dim == 768 else (16 if dim == 1024 else 8)

    model = mod.DhruvScratchLLM(
        vocab_size=vocab_size,
        dim=dim,
        n_layers=n_layers,
        n_heads=n_heads,
        hidden_dim=hidden_dim,
        max_seq_len=1024,
    ).to("cpu")
    model.load_state_dict(state, strict=True)
    model.eval()
    tok = Tokenizer.from_file(str(tok_p))
    vocab_map = tok.get_vocab()
    stop_ids = {
        tid for s in ("<|end|>", "<|eos|>") if (tid := vocab_map.get(s)) is not None
    }
    _CHAT_STATE.update({"ready": True, "model": model, "tok": tok, "stop_ids": stop_ids})
    return _CHAT_STATE


def generate_track_a_reply(prompt: str, temperature: float = 0.15, max_new_tokens: int = 140) -> dict[str, Any]:
    import torch

    t0 = time.perf_counter()
    with _CHAT_LOCK:
        eng = _get_track_a_engine()
        tok = eng["tok"]
        model = eng["model"]
        formatted = f"<|user|>{prompt.strip()}<|end|>\n<|assistant|>"
        in_ids = tok.encode(formatted).ids
        x = torch.tensor([in_ids], dtype=torch.long, device="cpu")
        out = model.generate(
            x,
            max_new_tokens=max(16, min(int(max_new_tokens), 256)),
            temperature=max(0.01, float(temperature)),
            top_k=40,
            top_p=0.9,
            repetition_penalty=1.15,
            stop_token_ids=eng["stop_ids"],
        )
        gen_ids = out[0, len(in_ids) :].tolist()
        decoded = tok.decode(gen_ids, skip_special_tokens=False)
        for end_tok in ("<|end|>", "<|eos|>"):
            if end_tok in decoded:
                decoded = decoded.split(end_tok, 1)[0]
        raw = decoded.strip()
        think_txt = ""
        ans_txt = raw
        if "<think>" in raw and "</think>" in raw:
            think_txt = raw.split("<think>", 1)[1].split("</think>", 1)[0].strip()
            ans_txt = raw.split("</think>", 1)[1].strip()
        return {
            "think": think_txt,
            "answer": ans_txt,
            "raw": raw,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.rstrip("/").endswith("/api/status"):
            self._send_json(200, collect_status())
            return
        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if not self.path.rstrip("/").endswith("/api/chat"):
            self._send_json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            prompt = str(req.get("prompt") or "").strip()
            if not prompt:
                self._send_json(400, {"error": "prompt is required"})
                return
            result = generate_track_a_reply(
                prompt=prompt,
                temperature=float(req.get("temperature", 0.15)),
                max_new_tokens=int(req.get("max_new_tokens", 140)),
            )
            self._send_json(200, result)
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": str(exc)})

    def log_message(self, _format: str, *_args: object) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Dhruv-LLM dashboard running on http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
