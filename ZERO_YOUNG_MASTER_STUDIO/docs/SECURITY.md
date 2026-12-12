# Security & Reliability Policy

1. **Input & Identifier Validation:** All project IDs, task IDs, and agent IDs are validated against `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$`.
2. **Path Confinement:** `resolve_confined_path()` prevents directory traversal (`../`) outside project workspaces.
3. **Parameterized SQLite Queries:** Every SQL query uses `?` parameter binding; no string interpolation of user input.
4. **Restricted Command Allowlist:** `run_allowlisted_command()` executes only `git`, `python3`, `pytest`, `ruff`, `mypy`, and `ffmpeg` with `shell=False`.
5. **No Automatic Public Publishing:** `PUBLISHER` forces `public_publish_authorized: false` until explicit user approval.
6. **Zero Hardcoded Secrets & Redaction:** Credentials come from `ZERO_OLLAMA_REMOTE_TOKEN` or owner-only `.secrets/ollama_remote.json` (`0600`), never `config/providers.json`, SQLite logs, or CLI output (`redact_secret()`).
7. **Remote Endpoint Validation & TLS:** Only `http`/`https` schemes are permitted; embedded URL credentials and link-local/metadata IPs (`169.254.0.0/16`) are blocked; unencrypted unauthenticated public IPs are rejected; `verify_tls: true` is the default.
8. **Explicit Pull Confirmation:** `zero ollama pull` never downloads models without explicit `--yes` or interactive user approval.
9. **Safe Model Tool Calls:** Ollama `tool_calls` are routed exclusively through `BaseAgent.invoke_tool()` and `ToolRegistry` role/permission checks — never direct shell or arbitrary code execution.
10. **Rate Limiting & Explicit Fallback:** Outbound remote requests enforce a sliding-window rate limit, and fallback between endpoints occurs only when explicitly enabled.
