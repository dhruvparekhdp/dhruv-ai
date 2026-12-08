# Tailscale Dev Node (`dhruv-ai`) — Neon + Data + Command Dashboard Guide

**Target machine:** `dhruv-ai` (`100.71.216.94` over Tailscale)  
**Verified specs (5 Dec 2026):** Debian 13 (`x86_64`), 15 GiB RAM (13 GiB free), 371 GiB free disk, Ollama active on `127.0.0.1:11434` (`qwen3:14b`, `qwen3:8b`, `deepseek-r1:8b`, `llama3.2:3b`), `tailscaled` active.  
**Database:** **Neon Postgres** (no local Postgres required).  
**Repo checkout:** `~/dhruv-ai-dev` (`origin/main` at `fdd17bd`)  
**Private exports:** `~/dhruv-exports/` (`chatgptdata2-12-26.zip`, `claude2-12-26/`, `claude2-12-26.json`)

---

## Step 1 — One-Time `sudo` Hardening on `dhruv-ai` (Keep Awake + Firewall)

SSH into `dhruv-ai` (`ssh dhruv-ai`) and run once:

```bash
# Keep Lenovo awake even with lid closed
sudo mkdir -p /etc/systemd/logind.conf.d
sudo tee /etc/systemd/logind.conf.d/server.conf >/dev/null <<'EOF'
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
IdleAction=ignore
EOF
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
sudo systemctl kill -s HUP systemd-logind

# Tailscale-only firewall + basic tools
sudo apt update && sudo apt install -y ufw sqlite3 jq curl python3-venv python3-pip
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on tailscale0
sudo ufw enable
```

---

## Step 2 — Configure Python Venv & Neon `.env` on `dhruv-ai`

```bash
ssh dhruv-ai
cd ~/dhruv-ai-dev
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements-dev.txt
```

Create `~/dhruv-ai-dev/.env` pointing to your **Neon** databases + local **Ollama**:

```dotenv
JARVIS_PASSCODE=your-strong-dev-passcode
JARVIS_HOST=127.0.0.1
JARVIS_PORT=8000
JARVIS_SCHEDULE=off
JARVIS_VAULT_ROOT=/home/dhruv/dhruv-vault

# Neon PostgreSQL (use your dev Neon branch/project URLs)
DATABASE_URL=postgresql://<user>:<pass>@<neon-host>/<db>?sslmode=require
MEMORY_DATABASE_URL=postgresql://<user>:<pass>@<neon-memory-host>/<memory_db>?sslmode=require

# Local Ollama on dhruv-ai (private, never leaves tailnet)
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:14b
```

---

## Step 3 — Boot Jarvis Dashboard + Lenovo Worker Node on `dhruv-ai`

Open **2 terminal tabs** (or `tmux` / `systemd` user services) on `dhruv-ai`:

### Tab 1: Jarvis Server & Web Command Dashboard
```bash
cd ~/dhruv-ai-dev
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Expose it securely **only on your Tailscale network** (from `dhruv-ai`):
```bash
sudo tailscale serve --bg 8000
```
Now you can open **`https://dhruv-ai.<your-tailnet>.ts.net`** (or SSH tunnel `ssh -N -L 8000:127.0.0.1:8000 dhruv-ai` -> `http://127.0.0.1:8000`) from your Mac, iPhone, or Watch!

### Tab 2: Enroll `dhruv-ai` as a Jarvis Fleet Node (Operate Everything From the Dashboard)
1. In the Jarvis Dashboard -> **Fleet & devices** -> click **Enroll a node** -> **Create enrollment token**.
2. On `dhruv-ai`, start the node agent (with safe allowlisted commands only):
```bash
cd ~/dhruv-ai-dev
.venv/bin/python -m nodes.pc.agent \
  --server http://127.0.0.1:8000 \
  --token <ENROLL_TOKEN> \
  --name dhruv-lenovo \
  --root /home/dhruv/dhruv-ai-dev \
  --root /home/dhruv/dhruv-vault \
  --root /home/dhruv/dhruv-exports \
  --allow ls git pytest python3 df free ollama
```
Once enrolled, you can inspect files, check system stats, and run safe allowlisted commands on `dhruv-ai` directly from the Jarvis Dashboard!

---

## Step 4 — Build the Dedicated Lenovo Control Panel in Cursor

Today, **Fleet & devices** shows enrolled nodes (`system.stats`, `fs.*`, `shell.exec`), **but does not yet have a dedicated Lenovo Control Panel** for:
- Live CPU / RAM / Swap / Disk / Battery / Temperature & Ollama loaded models (`GET /api/v1/nodes/{id}/telemetry`)
- One-click **Export Ingestion** from `~/dhruv-exports/` (`chatgptdata2-12-26.zip`, `claude2-12-26/`) with progress bar & conflict review
- One-click **Service Controls** (start/stop Ollama model warm-up, run tests, check Neon DB latency)

Use the Cursor prompt below (after `sprint/ui-happy-journey-fixes`) to add this directly to the Jarvis Dashboard:

> On `origin/main` (after `sprint/ui-happy-journey-fixes`), add a **Lenovo Command Panel** tab/section inside `#fleet` (`app/static/`) + `app/nodes/` endpoints:
> 1. Display live host telemetry from enrolled nodes (`CPU`, `RAM`, `Swap`, `Disk`, `Battery`, `Ollama models` via `ollama list` / `/api/tags`).
> 2. Add a safe allowlisted **Quick Actions** bar (Warm up `qwen3:14b`, Check Neon DB health, Pull `main`, Run `pytest`) routed through the node permission policy (`PolicyLevel.DANGEROUS` requires approval).
> 3. Add an **Exports Ingestion Launcher** pointing to `JARVIS_EXPORTS_DIR` (`~/dhruv-exports/`) so Dhruv can preview and trigger ChatGPT/Claude dataset imports directly from the dashboard.
> Add unit + UI tests and run `make check`.
