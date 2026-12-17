"""Real-time local status dashboard for Dhruv-LLM Kaggle & Hugging Face pipeline.

Run:
    /Users/dhruv/personal/dhruv-ai/.venv/bin/python llm-factory/dashboard.py
Then open http://127.0.0.1:8787
"""

from __future__ import annotations

import csv
import io
import json
import os
import subprocess
import sys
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
            est_minutes=480,
            start_dt=run_times.get("dhruvparekhdp/dhruv-track-b-teacher"),
        ),
        "label": "Track B: Qwen3-32B Teacher",
        "eta": "~7-9 hrs",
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

  <div class="card">
    <h2>Next Step: Colab Stage 3 Launcher</h2>
    <div class="meta">
      Wait for <code>dhruv-track-b-teacher</code> (<code>teacher_traces.jsonl</code>)
      or train directly on <code>dhruvdp/dhruv-llm-data</code> (1,558 scrubbed rows) on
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
refresh();
setInterval(refresh, 15000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.rstrip("/").endswith("/api/status"):
            body = json.dumps(collect_status()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format: str, *_args: object) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Dhruv-LLM dashboard running on http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
