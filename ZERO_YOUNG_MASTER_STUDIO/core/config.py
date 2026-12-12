"""Configuration and hardware-aware resource inspection for ZERO — YOUNG MASTER STUDIO."""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ZeroConfig:
    """Immutable runtime configuration loaded safely from environment variables."""

    version: str
    studio_name: str
    root_dir: Path
    db_path: Path
    projects_dir: Path
    output_dir: Path
    logs_dir: Path
    models_dir: Path
    offline_only: bool
    log_level: str
    max_ram_mb: int
    max_concurrent_agents: int
    single_model_mode: bool
    default_context_size: int
    llm_threads: int
    llm_timeout_seconds: int
    llm_backend: str
    llm_model_path: str
    llama_bin_path: str
    is_termux: bool
    device_profile: str = "DESKTOP"

    def to_safe_dict(self) -> dict[str, object]:
        """Return configuration suitable for display with no secrets."""
        raw = asdict(self)
        for key in ("root_dir", "db_path", "projects_dir", "output_dir", "logs_dir", "models_dir"):
            raw[key] = str(raw[key])
        return raw


def detect_termux() -> bool:
    """Detect whether the runtime is executing inside Android Termux."""
    prefix = os.environ.get("PREFIX", "")
    return "com.termux" in prefix or Path("/data/data/com.termux").exists()


def read_system_resources(root_dir: Path) -> dict[str, object]:
    """Read real CPU, RAM, and disk metrics using stdlib / /proc without external deps."""
    cpu_count = os.cpu_count() or 1
    load_avg: tuple[float, float, float] | None = None
    if hasattr(os, "getloadavg"):
        try:
            load_avg = os.getloadavg()
        except OSError:
            load_avg = None

    mem_total_mb: int | None = None
    mem_available_mb: int | None = None
    meminfo_path = Path("/proc/meminfo")
    if meminfo_path.exists():
        try:
            for line in meminfo_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    mem_total_mb = int(line.split()[1]) // 1024
                elif line.startswith("MemAvailable:"):
                    mem_available_mb = int(line.split()[1]) // 1024
        except (OSError, ValueError):
            pass

    proc_rss_mb: float | None = None
    status_path = Path("/proc/self/status")
    if status_path.exists():
        try:
            for line in status_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("VmRSS:"):
                    proc_rss_mb = round(int(line.split()[1]) / 1024.0, 2)
                    break
        except (OSError, ValueError):
            pass

    disk = shutil.disk_usage(root_dir)
    is_termux = detect_termux()
    arch = platform.machine()
    return {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "architecture": arch,
        "is_termux": is_termux,
        "is_android_arm64": is_termux and arch.lower() in {"aarch64", "arm64"},
        "cpu_cores": cpu_count,
        "load_avg": load_avg,
        "ram_total_mb": mem_total_mb,
        "ram_available_mb": mem_available_mb,
        "process_rss_mb": proc_rss_mb,
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_total_gb": round(disk.total / (1024**3), 2),
    }


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int, minimum: int = 1) -> int:
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value.strip())
        return max(minimum, parsed)
    except ValueError:
        return default


def load_config(root_override: Path | str | None = None) -> ZeroConfig:
    """Resolve configuration from ZERO_HOME or repository root."""
    if root_override is not None:
        root_dir = Path(root_override).resolve()
    elif os.environ.get("ZERO_HOME"):
        root_dir = Path(os.environ["ZERO_HOME"]).resolve()
    else:
        root_dir = Path(__file__).resolve().parent.parent

    db_env = os.environ.get("ZERO_DB_PATH", "memory/zero_studio.db")
    db_path = Path(db_env)
    if not db_path.is_absolute():
        db_path = (root_dir / db_path).resolve()

    projects_dir = (root_dir / "projects").resolve()
    output_dir = (root_dir / "output").resolve()
    logs_dir = (root_dir / "logs").resolve()
    models_dir = (root_dir / os.environ.get("ZERO_MODELS_DIR", "assets/models")).resolve()
    is_termux = detect_termux()
    cpu_count = os.cpu_count() or 1
    conservative_threads = max(1, min(4, cpu_count // 2 or 1)) if is_termux else max(1, min(4, cpu_count))
    raw_profile = os.environ.get("ZERO_DEVICE_PROFILE", "").strip().upper()
    if raw_profile in {"MOBILE", "DESKTOP"}:
        device_profile = raw_profile
    else:
        device_profile = "MOBILE" if is_termux else "DESKTOP"

    default_concurrency = 1 if device_profile == "MOBILE" else min(2, max(1, cpu_count // 2 or 1))

    return ZeroConfig(
        version="2.0.0",
        studio_name="ZERO — YOUNG MASTER STUDIO",
        root_dir=root_dir,
        db_path=db_path,
        projects_dir=projects_dir,
        output_dir=output_dir,
        logs_dir=logs_dir,
        models_dir=models_dir,
        offline_only=_parse_bool(os.environ.get("ZERO_OFFLINE_ONLY"), True),
        log_level=os.environ.get("ZERO_LOG_LEVEL", "INFO").upper(),
        max_ram_mb=_parse_int(os.environ.get("ZERO_MAX_RAM_MB"), 8192, minimum=256),
        max_concurrent_agents=_parse_int(os.environ.get("ZERO_MAX_CONCURRENT_AGENTS"), default_concurrency, minimum=1),
        single_model_mode=_parse_bool(os.environ.get("ZERO_SINGLE_MODEL_MODE"), True),
        default_context_size=_parse_int(os.environ.get("ZERO_DEFAULT_CTX_SIZE"), 2048, minimum=256),
        llm_threads=_parse_int(os.environ.get("ZERO_LLM_THREADS"), conservative_threads, minimum=1),
        llm_timeout_seconds=_parse_int(os.environ.get("ZERO_LLM_TIMEOUT_SEC"), 90, minimum=5),
        llm_backend=os.environ.get("ZERO_LLM_BACKEND", "llama.cpp").strip() or "llama.cpp",
        llm_model_path=os.environ.get("ZERO_LLM_MODEL_PATH", "").strip(),
        llama_bin_path=os.environ.get("ZERO_LLAMA_BIN", "").strip(),
        is_termux=is_termux,
        device_profile=device_profile,
    )
