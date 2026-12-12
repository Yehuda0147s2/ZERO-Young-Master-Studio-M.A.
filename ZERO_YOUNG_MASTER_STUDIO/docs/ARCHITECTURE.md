# Architecture — ZERO — YOUNG MASTER STUDIO

## Design Principles
1. **Local-First & Open-Source-Only:** Runs offline on Python 3.11+ and SQLite without proprietary SDKs or paid cloud APIs.
2. **CLI-First Control Plane:** Every subsystem is driven and testable via the `zero` executable.
3. **Decoupled Intelligence vs. Behavior State:** Agents execute tasks (`BaseAgent.execute`) independently from their visual digital-human state (`IDLE`, `WORKING`, `WAITING`, `SPEAKING`, `COMPLETED`, `ERROR`).
4. **No Simulated Completion:** `TaskManager.transition(..., COMPLETED)` rejects completion unless declared `output_files` exist on disk and are non-empty.

## Dual Ollama + Multi-Provider Topology (v0.3.0)

```
                     ZERO CORE (Android / Desktop)
                                   |
                           PROVIDER MANAGER
                                   |
            +----------------------+----------------------+
            |                      |                      |
      REMOTE OLLAMA          LOCAL OLLAMA             llama.cpp
      Primary Path           Experimental (Android)   Independent GGUF
      LAN / VPN / TLS        127.0.0.1:11434          Local Binary/GGUF
            |                      |                      |
            +----------------------+----------------------+
                                   |
                           AI PROVIDER API
                                   |
                     +-------------+-------------+
                     |                           |
                AGENT SYSTEM                ECHO SYSTEM
                     |                           |
                     +-------------+-------------+
                                   |
                           SQLITE MEMORY + EMBEDDINGS
```

## Module Map
- `core/config.py`: Termux/Linux hardware detection (`/proc/meminfo`, CPU count, disk space) and safe environment config (`single_model_mode`, `default_context_size`, `llama_bin_path`).
- `core/permissions.py`: Identifier regex validation, strict base-directory path confinement, and allowlisted subprocess runner (`shell=False`).
- `core/resource_manager.py`: RAM/CPU/disk monitoring, single-model unloading enforcement, and low-memory recovery.
- `core/tool_registry.py`: Schema, permission, timeout, and SQLite audit log wrapper for safe local agent tools (no unrestricted shell).
- `core/task_manager.py`: 9-state task machine, dependency DAG checking, retry counter, and artifact validation.
- `core/scheduler.py`: RAM-aware concurrency cap and topological dependency selection.
- `core/orchestrator.py`: `ZeroOrchestrator` coordinating projects, `ProviderManager`, `agent_think`, and resumable ECHO multi-agent collaboration (`collaborate_project`).
- `integrations/providers/`: Unified `AIProvider` contract, `ProviderConfiguration`, `SecretStore`, URL/IP safety validator, `SlidingWindowRateLimiter`, `ProviderHealthMonitor`, `LlamaCppProvider`, and `ProviderManager`.
- `integrations/ollama/`: Zero-dependency HTTP/HTTPS `OllamaClient` + `LocalOllamaProvider` and `RemoteOllamaProvider`.
- `integrations/llm/`: Optional local `llama.cpp` inference adapter, pure-Python GGUF v2/v3 header parser, `ModelRegistry`, and `ModelManager`.
- `communication/`: `EchoMessageBus` (`agent_request`, `agent_response`, `task_delegation`, `task_handoff`, `correlation_id` metadata) + `MessageQueue` + `MessageHistory` backed by SQLite.
- `agents/`: 10 concrete agent implementations, role prompt files (`agents/prompts/*.md`), and `AgentRegistry`.
- `memory/`: SQLite migrations (`001_initial.sql`, `002_phase3_intelligence.sql`, `003_v030_dual_ollama.sql`), `MemoryManager` (short-term windows + cosine-similarity semantic search), `AgentMemoryStore`, and `ProjectMemoryStore`.
