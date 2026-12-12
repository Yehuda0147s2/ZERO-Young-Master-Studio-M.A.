# CLI Reference — `zero`

Global flag: `--json` (available before any subcommand, e.g., `zero --json status`).

| Command | Description | Example |
| --- | --- | --- |
| `zero init` | Initialize directories, SQLite schema, and 10 agents. | `./zero init` |
| `zero status` | Show initialization state, DB counts, ECHO bus, local AI, and hardware info. | `./zero status` |
| `zero ai status` | Show `llama.cpp` runtime availability, RAM budget, and model counts. | `./zero ai status` |
| `zero ai providers` | List configured AI providers (`ollama`, `llama.cpp`) and endpoint health. | `./zero ai providers` |
| `zero ai provider status` | Show detailed provider selection, fallback policy, and endpoint diagnostics. | `./zero ai provider status` |
| `zero ai provider set <NAME>` | Switch active AI provider (`ollama`, `remote-ollama`, `local-ollama`, `llama.cpp`). | `./zero ai provider set ollama` |
| `zero ollama status` | Show combined Dual Ollama (Remote + Local) status. | `./zero ollama status` |
| `zero ollama local status` | Inspect experimental Local Ollama binary and loopback availability. | `./zero ollama local status` |
| `zero ollama remote status` | Inspect Remote Ollama reachability, TLS verification, and auth configuration. | `./zero ollama remote status` |
| `zero ollama remote configure` | Configure Remote Ollama URL, model, TLS, and token (`--token-env` / `--prompt-token`). | `./zero ollama remote configure --url http://192.168.1.50:11434 --model qwen2.5:3b` |
| `zero ollama models` | List models available via Ollama (`/api/tags`). | `./zero ollama models --mode remote` |
| `zero ollama running` | List models currently loaded in Ollama memory (`/api/ps`). | `./zero ollama running` |
| `zero ollama inspect <MODEL>` | Inspect Ollama model family, parameters, and capabilities (`/api/show`). | `./zero ollama inspect qwen2.5:3b` |
| `zero ollama pull <MODEL>` | Pull an Ollama model after explicit confirmation (`--yes` or interactive prompt). | `./zero ollama pull qwen2.5:3b --yes` |
| `zero ollama test <MODEL>` | Run a structured JSON verification prompt on Ollama. | `./zero ollama test qwen2.5:3b` |
| `zero ollama chat <MODEL> <PROMPT>` | Chat with Ollama (`--stream`, `--json-format`, `--mode`). | `./zero ollama chat qwen2.5:3b "Explain ZERO"` |
| `zero ollama embeddings <MODEL> <TEXT>` | Generate embeddings and optionally store them in SQLite (`--store-key`). | `./zero ollama embeddings nomic-embed-text:latest "3D studio" --store-key scene` |
| `zero ai models list` | List registered and locally discovered GGUF models. | `./zero ai models list` |
| `zero ai models register <PATH>` | Inspect and register a local `.gguf` file without auto-downloading. | `./zero ai models register assets/models/qwen.gguf` |
| `zero ai models inspect <MODEL>` | Inspect GGUF header validity, RAM estimate, and runtime readiness. | `./zero ai models inspect local-q4` |
| `zero ai models test <MODEL>` | Validate GGUF file and run a real `llama.cpp` test inference prompt. | `./zero ai models test local-q4` |
| `zero ai models load <MODEL>` | Mark/load a model under single-model and RAM budget limits. | `./zero ai models load local-q4` |
| `zero ai models unload [MODEL]` | Unload active model(s) to free host RAM. | `./zero ai models unload` |
| `zero ai infer <MODEL> <PROMPT>` | Run direct local inference with configurable context, threads, and timeout. | `./zero ai infer local-q4 "Explain your role in ZERO"` |
| `zero agent think <ID> <PROMPT>` | Run role-specific reasoning with persistent memory and active AI provider. | `./zero agent think NOVA "Research AI"` |
| `zero agent execute <ID> <TASK_ID>` | Execute a specific assigned task verifying ownership. | `./zero agent execute NOVA TSK-1234ABCD` |
| `zero agents list` | List all 10 registered workforce agents and assigned studio rooms. | `./zero agents list` |
| `zero agents status` | Show health, digital-human behavior state, workload, and active task. | `./zero agents status` |
| `zero agents run <ID>` | Execute a focused single-agent task. | `./zero agents run NOVA --objective "AI Basics"` |
| `zero agents collaborate <PROJECT_ID>` | Run ECHO-coordinated multi-agent collaboration across all role agents. | `./zero agents collaborate PRJ-1234ABCD` |
| `zero memory inspect` | Show SQLite memory counts and recent conversation turns. | `./zero memory inspect` |
| `zero memory search <QUERY>` | Search agent, project, conversation, and task memory. | `./zero memory search "artificial"` |
| `zero echo status` | Show ECHO message counts and active subscribers. | `./zero echo status` |
| `zero echo history` | Query persisted ECHO messages (`--project`, `--agent`, `--limit`). | `./zero echo history --limit 10` |
| `zero echo send` | Send a structured message via ECHO (`--from`, `--to`, `--content`). | `./zero echo send --from ZERO --to NOVA --content "Verify sources"` |
| `zero project create` | Create a new project workspace and 9-stage dependency task plan. | `./zero project create "AI Education"` |
| `zero project list` | List all projects stored in SQLite. | `./zero project list` |
| `zero project show <ID>` | Inspect project metadata, tasks, and memory. | `./zero project show PRJ-1234ABCD` |
| `zero project run <ID>` | Execute all pending tasks for a project in dependency order. | `./zero project run PRJ-1234ABCD` |
| `zero world status` | Inspect virtual HQ rooms and Young Master character lock status. | `./zero world status` |
| `zero world characters` | List Young Master and the 10 digital workforce specs. | `./zero world characters` |
| `zero factory research` | Dispatch NOVA to research a topic and save markdown/JSON artifacts. | `./zero factory research "Artificial Intelligence"` |
| `zero factory video` | Run full Phase 1 multi-agent pre-production pipeline for a topic. | `./zero factory video "Artificial Intelligence"` |
| `zero evolution inspect` | AST-parse Python modules, verify tool/AI registry counts, and inspect Git status. | `./zero evolution inspect` |
| `zero evolution test` | Run the automated unit, integration, and system test suite. | `./zero evolution test` |
| `zero logs` | View recent SQLite system logs (`--limit`, `--level`). | `./zero logs --limit 20` |
| `zero doctor` | Run environment, DB, and external tool availability checks. | `./zero doctor` |
| `zero config show` | Display safe non-secret runtime configuration values. | `./zero config show` |
