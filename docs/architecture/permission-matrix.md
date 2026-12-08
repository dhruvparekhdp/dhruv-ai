# Permission matrix

Every registered tool is listed here. `tests/security/test_hardening.py` fails when the registry and this file disagree.

| Tool | Where it runs | Notes |
|---|---|---|
| `brain.escalate` | cloud | Chat-only request. It does not call another agent. |
| `devices.status` | cloud | Reads device check-ins. |
| `extract_document` | cloud | Reads only `JARVIS_UPLOAD_DIR`. |
| `fs.delete` | node | Dangerous. Requires approval. |
| `fs.list` | node | Read inside the node root. |
| `fs.read` | node | Read inside the node root. |
| `fs.write` | node | Write inside the node root. |
| `http.check` | cloud | External. Goes through the network guard. |
| `knowledge.lookup` | cloud | Fixed Wikipedia and Wikidata endpoints. |
| `memory.forget` | cloud | Dangerous. Requires approval. |
| `memory.read` | cloud | Granted scopes only. |
| `memory.search` | cloud | Omitted scope is not every scope. |
| `memory.write` | cloud | Internal write. |
| `missions.propose` | cloud | The scheduler, not the model, starts the mission. |
| `repo.diff` | cloud | Read-only diff inside one task workspace. |
| `repo.inspect` | cloud | Read-only. Secret-shaped paths are skipped. |
| `repo.read` | cloud | Read-only file inside one task workspace. |
| `repo.search` | cloud | Read-only search inside one task workspace. |
| `shell.exec` | node | Dangerous. Requires approval. |
| `skills.request` | cloud | Records a missing skill. It does not install one. |
| `system.stats` | node | Read-only host stats. |
| `tasks.suggest` | cloud | Suggests a todo. It does not complete one. |
| `trading.crypto.outcomes` | cloud | Read. Missing adapter is unavailable. |
| `trading.crypto.read` | cloud | Read. Missing adapter is unavailable. |
| `trading.nse.outcomes` | cloud | Read. Missing adapter is unavailable. |
| `trading.nse.read` | cloud | Read. Missing adapter is unavailable. |
| `web.fetch` | cloud | Public read. Private addresses are refused. No approval card. |
| `workspace.intake` | cloud | Copies a granted repository into the task directory. |
| `workspace.run_check` | cloud | Runs one allowlisted check in a sandbox, or refuses. |
| `workspace.run_checks` | cloud | Runs the allowlisted checks in a sandbox, or refuses. |
| `workspace.write_patch` | cloud | Writes a patch inside the task directory. |
| `web.search` | cloud | Public read. Unconfigured search is an error, not a fabricated list. |
