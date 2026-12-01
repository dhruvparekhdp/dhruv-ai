# Lenovo home server — day 1 runbook

**For:** Dhruv, 2 Dec 2026. About 4–6 hours, done from the Mac over Tailscale.  
**Feeds:** Sprint 23 (home server) and Sprint 24 (datasets). Record results in [`HOME-SERVER-STATUS.md`](HOME-SERVER-STATUS.md).  
**Nothing here touches production on EC2.** Step 9 is optional and changes EC2 only if you choose to.

## What the machine looked like on 1 Dec (read-only check)

| Item | Value |
|---|---|
| Tailnet name / IP | `dhruv-ai` / 100.71.216.94 (EC2 is `jarvis-ec2` / 100.95.0.104) |
| OS / CPU / RAM | Debian 13 (trixie), i5-1235U (12 threads), 15 GiB (about 9.6 GiB available while the desktop runs) |
| Disk | 452 GB, 375 GB free |
| Boots to | `graphical.target` (desktop running) |
| Battery | 52%; lid behaviour not configured |
| Installed | Ollama (running), Tailscale (running), git, Python 3.13 |
| Missing | Docker, Python 3.12, `uv` |
| Ollama models | `qwen3:14b` (9.3 GB), `qwen3:8b`, `deepseek-r1:8b`, `llama3.2:3b`, and `kimi-k2.6:cloud`. **The last one runs in the cloud**, so treat it as an external provider, not local |
| Existing folders | `~/jarvis-eval` (old Jarvis copy), `~/lab`, `~/lab-ov` (OpenVINO venv), `~/intel` |

**Leave these alone today:**
- the existing folders;
- the Ollama service;
- the desktop session until step 2.

## Step 0 — Connect

From the Mac:

```bash
ssh dhruv-ai                       # works over Tailscale today (key-based)
```

## Step 1 — Record the baseline

```bash
uname -a; . /etc/os-release; echo $PRETTY_NAME
sudo dmidecode -s system-product-name; sudo dmidecode -s system-version   # exact Lenovo model
free -h; df -h /; lsblk
ollama list; systemctl is-active ollama tailscaled
ls /sys/class/power_supply/; cat /sys/class/power_supply/BAT*/status
```

Paste the output into `HOME-SERVER-STATUS.md` → "Baseline".

## Step 2 — Always on: no sleep, gentle on the battery

**Never suspend, even with the lid closed:**

```bash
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
```

**Battery: stop charging around 60–80% while always plugged in.** Use whichever of these exists for your model:

```bash
ls /sys/class/power_supply/BAT0/charge_control_end_threshold 2>/dev/null && \
  echo 80 | sudo tee /sys/class/power_supply/BAT0/charge_control_end_threshold        # ThinkPad-style
ls /sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode 2>/dev/null && \
  echo 1 | sudo tee /sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode         # IdeaPad-style (~60%)
```

These reset on reboot. If one works, make it permanent with a small systemd unit (Sprint 23 HS-02 adds it).

**Optional: headless, to free about 1–2 GB of RAM for models.** This matches D-026. It is reversible with `set-default graphical.target`.

```bash
sudo systemctl set-default multi-user.target     # takes effect at next boot
```

**BIOS (at the next reboot, by hand):** set "Power on after AC loss" if the model offers it.

## Step 3 — Updates and a firewall that only trusts the tailnet

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y unattended-upgrades ufw jq curl ca-certificates sqlite3 postgresql-client htop lm-sensors
sudo dpkg-reconfigure -plow unattended-upgrades

sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on tailscale0
sudo ufw enable
sudo ufw status verbose
```

**Check from the Mac that SSH still works** (`ssh dhruv-ai`) before closing the current session.

**Docker caveat.** Docker-published ports bypass ufw. Every container below binds to `127.0.0.1` only and is exposed to the tailnet through `tailscale serve`.

## Step 4 — Docker, Postgres 16 and SearXNG

```bash
# Docker Engine from Docker's repository (trixie). Fallback: sudo apt install -y docker.io docker-compose
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/debian/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian trixie stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt update && sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker "$USER"     # log out and back in (or `newgrp docker`)

sudo mkdir -p /srv/pg /srv/searxng /srv/data
sudo chown -R "$USER" /srv/data
```

**Postgres 16**, used for the test suite now and the self-hosted database later. Generate a password and keep it in your password manager:

```bash
PGPASS=$(openssl rand -hex 16); echo "postgres password: $PGPASS"
docker run -d --name pg16 --restart unless-stopped \
  -e POSTGRES_USER=jarvis -e POSTGRES_PASSWORD="$PGPASS" -e POSTGRES_DB=jarvis_test \
  -v /srv/pg:/var/lib/postgresql/data -p 127.0.0.1:5432:5432 postgres:16
docker exec pg16 pg_isready -U jarvis
```

**SearXNG**, keyless web search for Sprint 09:

```bash
docker run -d --name searxng --restart unless-stopped \
  -p 127.0.0.1:8888:8080 -v /srv/searxng:/etc/searxng \
  -e SEARXNG_BASE_URL=http://dhruv-ai:8888/ searxng/searxng
sleep 10
sudo sed -i 's/^\(\s*\)- html$/\1- html\n\1- json/' /srv/searxng/settings.yml      # enable JSON output
sudo sed -i "s/ultrasecretkey/$(openssl rand -hex 32)/" /srv/searxng/settings.yml
docker restart searxng && sleep 5
curl -s 'http://127.0.0.1:8888/search?q=reserve+bank+of+india&format=json' | jq '.results | length'
```

If the `sed` for JSON did not apply, open `/srv/searxng/settings.yml`, find `search: formats:` and add `- json`.

**Expose SearXNG to the tailnet only.** If the flags differ, check `tailscale serve --help`:

```bash
sudo tailscale serve --bg --tcp 8888 tcp://127.0.0.1:8888
```

From the Mac: `curl -s 'http://dhruv-ai:8888/search?q=test&format=json' | jq '.results|length'`

## Step 5 — Python 3.12 and the Jarvis test suite on the Lenovo

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.local/bin/env
uv python install 3.12
mkdir -p ~/src && git clone https://github.com/dhruvparekhdp/dhruv-ai.git ~/src/dhruv-ai
cd ~/src/dhruv-ai && uv venv -p 3.12 .venv && uv pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q                                                        # SQLite
JARVIS_TEST_DATABASE_URL="postgresql://jarvis:$PGPASS@127.0.0.1:5432/jarvis_test" .venv/bin/python -m pytest -q
```

Record both counts. This clones `main`, so the counts reflect what is merged, not the uncommitted work on the Mac.

## Step 6 — Ollama: reachable on the tailnet, and benchmarked

**Listen on all interfaces; ufw still allows only the tailnet:**

```bash
sudo systemctl edit ollama
# add:
# [Service]
# Environment="OLLAMA_HOST=0.0.0.0:11434"
# Environment="OLLAMA_KEEP_ALIVE=10m"
sudo systemctl restart ollama
```

From the Mac: `curl -s http://dhruv-ai:11434/api/tags | jq '.models[].name'`

**Speed benchmark** (on the Lenovo). It runs a fixed prompt per model and reports load time and tokens per second:

```bash
cat > ~/bench.sh <<'EOF'
#!/usr/bin/env bash
P='Explain in 5 bullet points what a central bank does. Be concise.'
for m in llama3.2:3b qwen3:8b deepseek-r1:8b qwen3:14b; do
  curl -s http://127.0.0.1:11434/api/generate \
    -d "{\"model\":\"$m\",\"prompt\":\"$P /no_think\",\"stream\":false,\"options\":{\"num_predict\":200}}" |
  jq -c --arg m "$m" '{model:$m, load_s:(.load_duration/1e9|.*100|round/100),
        prompt_tok_s:(.prompt_eval_count/(.prompt_eval_duration/1e9)|round),
        gen_tok_s:(.eval_count/(.eval_duration/1e9)|.*10|round/10), tokens:.eval_count}'
done
free -h | head -2
EOF
chmod +x ~/bench.sh && ~/bench.sh | tee ~/bench-$(date +%F).jsonl
```

**Tool-calling check.** Jarvis's chat loop needs tool calls:

```bash
for m in llama3.2:3b qwen3:8b; do
curl -s http://127.0.0.1:11434/api/chat -d '{
  "model":"'$m'","stream":false,
  "messages":[{"role":"user","content":"What is the battery level of my iPhone?"}],
  "tools":[{"type":"function","function":{"name":"devices.status","description":"Latest state of the user devices",
            "parameters":{"type":"object","properties":{}}}}]}' |
  jq -c --arg m "$m" '{model:$m, tool_calls:(.message.tool_calls // [] | map(.function.name)), text:(.message.content[0:80])}'
done
```

**What good looks like on this CPU:**
- 3B: roughly 15–25 tokens/s;
- 8B: roughly 6–12 tokens/s;
- 14B: noticeably slower, and memory-tight with the desktop running.

Record the real numbers; Sprint 23 chooses the local fallback model from them. The `/no_think` suffix turns off Qwen3's visible reasoning for short answers.

## Step 7 — Datasets: download the trusted set

Sprint 24 explains the choice of each set. Download only, nothing is loaded into Jarvis yet. Total is about 0.8 GB.

```bash
uv tool install "huggingface_hub[cli]"
mkdir -p /srv/data/hf && cd /srv/data/hf

# Reference corpora: Wikipedia snapshots (CC BY-SA). Japanese (3.9 GB) is skipped for now.
for c in simple hi gu mr; do
  hf download wikimedia/wikipedia --repo-type dataset --include "20231101.$c/*" --local-dir wikipedia
done

# Benchmarks: measurement only, never training
for d in openai/gsm8k openai/MMMLU google/IFEval google/frames-benchmark \
         ai4bharat/MILU-1.5 ai4bharat/IndicQA ai4bharat/IndicIFEval basicv8vc/SimpleQA; do
  hf download "$d" --repo-type dataset --local-dir "bench/${d//\//__}"
done

# Pin exactly what was downloaded (dataset commit SHAs) for reproducibility
for d in wikimedia/wikipedia openai/gsm8k openai/MMMLU google/IFEval google/frames-benchmark \
         ai4bharat/MILU-1.5 ai4bharat/IndicQA ai4bharat/IndicIFEval basicv8vc/SimpleQA; do
  printf '%s %s\n' "$d" "$(curl -s https://huggingface.co/api/datasets/$d | jq -r .sha)"
done | tee /srv/data/hf/PINNED.txt
du -sh /srv/data/hf/*
```

If a download asks you to log in or accept terms, run `hf auth login` with a **read-only** token from huggingface.co → Settings → Tokens.

## Step 8 — Nightly backup of production data onto the Lenovo

A free off-site copy of Neon, pulled over the internet with TLS:

```bash
sudo install -o root -g root -m 0600 /dev/null /etc/jarvis-backup.env
sudoedit /etc/jarvis-backup.env        # DATABASE_URL=postgresql://...  (copy from /etc/jarvis.env on EC2)
sudo mkdir -p /srv/backups/jarvis

sudo tee /usr/local/bin/jarvis-backup >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
. /etc/jarvis-backup.env
f=/srv/backups/jarvis/neon-$(date -u +%Y%m%dT%H%M%SZ).dump
pg_dump --format=custom --no-owner "$DATABASE_URL" -f "$f"
ls -1t /srv/backups/jarvis/neon-*.dump | tail -n +15 | xargs -r rm -f
EOF
sudo chmod 0750 /usr/local/bin/jarvis-backup

sudo tee /etc/systemd/system/jarvis-backup.service >/dev/null <<'EOF'
[Unit]
Description=Back up Jarvis Neon database
[Service]
Type=oneshot
ExecStart=/usr/local/bin/jarvis-backup
EOF
sudo tee /etc/systemd/system/jarvis-backup.timer >/dev/null <<'EOF'
[Unit]
Description=Nightly Jarvis backup
[Timer]
OnCalendar=*-*-* 02:30:00 Asia/Kolkata
Persistent=true
[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now jarvis-backup.timer
sudo systemctl start jarvis-backup.service && ls -lh /srv/backups/jarvis
```

If `pg_dump` reports a server version mismatch, install the matching client (`postgresql-client-17`) or run it through `docker run --rm postgres:17 pg_dump …`.

**Restore test.** Proves the backup is usable:

```bash
createdb -h 127.0.0.1 -U jarvis restore_check
pg_restore -h 127.0.0.1 -U jarvis -d restore_check --no-owner "$(ls -1t /srv/backups/jarvis/neon-*.dump | head -1)"
psql -h 127.0.0.1 -U jarvis -d restore_check -c '\dt' | head
```

## Step 9 — Optional: the Lenovo's Ollama as Jarvis's last-resort fallback

This changes the **production** environment on EC2, so do it only if you want it today. Jarvis already supports Ollama as the final fallback when Groq and Gemini both fail.

On `jarvis-ec2`:

```bash
sudoedit /etc/jarvis.env
#   JARVIS_OLLAMA=1
#   OLLAMA_BASE_URL=http://dhruv-ai:11434
#   OLLAMA_MODEL=qwen3:8b            # or the best tool-calling model from step 6
sudo systemctl restart jarvis && curl -fsS http://127.0.0.1:8000/ready | jq .checks.integrations
```

**Caveat (Sprint 07 audit):** Jarvis's Ollama engine does not yet pass tools. While on this fallback, chat answers without devices, memory or lookup. Sprint 23 HS-04 fixes it.

## Not today

**Do not enrol the Lenovo as a Jarvis node with command execution yet.** The 1 Dec audit showed the node agent runs any shell command, chained ones included. Enrol it after Sprint 08 SKL-001 is merged (Sprint 23 HS-06).

## Done when

The "Day 1" table in `HOME-SERVER-STATUS.md` is filled in:
- sleep disabled;
- firewall on;
- Docker, Postgres and SearXNG running;
- both test counts recorded;
- Ollama benchmark and tool-call results recorded;
- datasets downloaded and pinned;
- one backup taken and restored.
