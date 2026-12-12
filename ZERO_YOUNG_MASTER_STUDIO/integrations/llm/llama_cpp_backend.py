"""llama.cpp local inference backend adapter with version, compatibility, hardware accel, and RAM telemetry."""

from __future__ import annotations

import importlib.util
import os
import platform
import resource
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from core.config import ZeroConfig
from integrations.llm.types import InferenceRequest, InferenceResponse

CANDIDATE_BINARIES = ("llama-cli", "llama-completion", "llama-simple", "main")


def _read_mem_available_mb() -> int | None:
    meminfo = Path("/proc/meminfo")
    if not meminfo.exists():
        return None
    try:
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError):
        return None
    return None


def _read_child_peak_rss_mb() -> float:
    try:
        ru = resource.getrusage(resource.RUSAGE_CHILDREN)
        # Linux ru_maxrss is in KB; macOS is in bytes
        divisor = 1024.0 * 1024.0 if platform.system() == "Darwin" else 1024.0
        return round(ru.ru_maxrss / divisor, 2)
    except Exception:
        return 0.0


class LlamaCppBackend:
    """Executes local GGUF inference through llama.cpp without cloud APIs or auto-downloads."""

    def __init__(self, config: ZeroConfig) -> None:
        self.config = config

    def detect_binary(self) -> str | None:
        if self.config.llama_bin_path:
            explicit = Path(self.config.llama_bin_path).expanduser()
            if explicit.is_file() and os.access(explicit, os.X_OK):
                return str(explicit)
            return None
        for name in CANDIDATE_BINARIES:
            found = shutil.which(name)
            if found:
                return found
        termux_usr_bin = Path("/data/data/com.termux/files/usr/bin")
        if termux_usr_bin.is_dir():
            for name in CANDIDATE_BINARIES:
                candidate = termux_usr_bin / name
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return str(candidate)
        return None

    def detect_python_binding(self) -> dict[str, Any]:
        spec = importlib.util.find_spec("llama_cpp")
        if spec is None:
            return {"installed": False, "version": None}
        version: str | None = None
        try:
            import llama_cpp  # type: ignore[import-not-found]

            version = str(getattr(llama_cpp, "__version__", "installed"))
        except Exception as exc:
            return {"installed": True, "version": None, "error": str(exc)}
        return {"installed": True, "version": version}

    def verify_executable(self, binary: str | None) -> dict[str, Any]:
        """Verify binary executes cleanly and extract exact version string when reported."""
        if not binary:
            return {
                "compatible": False,
                "version": None,
                "error": "No llama.cpp executable found in PATH or ZERO_LLAMA_BIN.",
            }
        bin_path = Path(binary)
        if not bin_path.is_file() or not os.access(bin_path, os.X_OK):
            return {
                "compatible": False,
                "version": None,
                "error": f"Executable not found or not executable: {binary}",
            }

        for flag in ("--version", "-h"):
            try:
                proc = subprocess.run(
                    [binary, flag],
                    cwd=str(self.config.root_dir),
                    capture_output=True,
                    text=True,
                    timeout=3,
                    shell=False,
                    check=False,
                )
                combined = (proc.stdout + "\n" + proc.stderr).strip()
                first_line = combined.splitlines()[0].strip() if combined else ""
                if proc.returncode == 0 or "usage:" in combined.lower() or "llama" in combined.lower():
                    return {
                        "compatible": True,
                        "version": first_line[:160] if first_line else "compatible",
                        "error": None,
                    }
            except (OSError, subprocess.TimeoutExpired) as exc:
                return {
                    "compatible": False,
                    "version": None,
                    "error": f"Executable compatibility check failed for {binary}: {exc}",
                }

        return {
            "compatible": False,
            "version": None,
            "error": f"Executable {binary} did not respond cleanly to --version or -h.",
        }

    def detect_hardware_acceleration(self) -> dict[str, Any]:
        """Detect hardware acceleration capabilities conservatively without assuming GPU support."""
        backends = ["cpu"]
        details: dict[str, Any] = {"cpu": True, "neon_asimd": False, "cuda": False, "vulkan": False, "opencl": False}

        arch = platform.machine().lower()
        cpuinfo = Path("/proc/cpuinfo")
        if arch in {"aarch64", "arm64"} and cpuinfo.exists():
            try:
                text = cpuinfo.read_text(encoding="utf-8", errors="ignore").lower()
                if "asimd" in text or "neon" in text:
                    details["neon_asimd"] = True
                    backends.append("arm64-neon")
            except OSError:
                pass

        if shutil.which("nvidia-smi"):
            try:
                nv = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=2, shell=False)
                if nv.returncode == 0 and nv.stdout.strip():
                    details["cuda"] = True
                    backends.append("cuda")
            except (OSError, subprocess.TimeoutExpired):
                pass

        if shutil.which("vulkaninfo"):
            details["vulkan"] = True
            backends.append("vulkan")

        if shutil.which("clinfo"):
            details["opencl"] = True
            backends.append("opencl")

        return {
            "default_backend": "cpu",
            "available_backends": backends,
            "capabilities": details,
        }

    def get_runtime_status(self) -> dict[str, Any]:
        binary = self.detect_binary()
        exe_check = self.verify_executable(binary) if binary else {
            "compatible": False,
            "version": None,
            "error": "No llama.cpp binary found.",
        }
        py_info = self.detect_python_binding()
        accel = self.detect_hardware_acceleration()

        cli_ready = bool(binary and exe_check["compatible"])
        py_ready = bool(py_info.get("installed") and not py_info.get("error"))
        available = cli_ready or py_ready
        mode = "llama-cli" if cli_ready else ("llama_cpp_python" if py_ready else "unavailable")

        return {
            "backend": "llama.cpp",
            "available": available,
            "mode": mode,
            "binary_path": binary,
            "binary_compatible": exe_check["compatible"],
            "runtime_version": exe_check["version"] or py_info.get("version"),
            "compatibility_error": None if available else (exe_check["error"] or py_info.get("error")),
            "python_binding": py_info,
            "hardware_acceleration": accel,
            "single_model_mode": self.config.single_model_mode,
            "default_context_size": self.config.default_context_size,
            "default_threads": self.config.llm_threads,
            "default_timeout_seconds": self.config.llm_timeout_seconds,
        }

    def generate(
        self,
        model_path: Path,
        model_id: str,
        request: InferenceRequest,
        threads: int | None = None,
    ) -> InferenceResponse:
        started = time.monotonic()
        effective_threads = max(1, threads or request.threads or self.config.llm_threads)

        if not model_path.is_file():
            return InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model_id,
                text="",
                unavailable=True,
                validation_status="invalid_gguf_file",
                failure_category="invalid_gguf_file",
                error=f"GGUF model file missing at {model_path}",
            )

        binary = self.detect_binary()
        if binary:
            exe_check = self.verify_executable(binary)
            if not exe_check["compatible"]:
                return InferenceResponse(
                    ok=False,
                    backend="llama.cpp",
                    model_id=model_id,
                    text="",
                    unavailable=True,
                    validation_status="missing_executable",
                    failure_category="missing_executable",
                    duration_ms=int((time.monotonic() - started) * 1000),
                    error=exe_check["error"],
                )
            return self._run_cli_inference(
                binary,
                model_path,
                model_id,
                request,
                effective_threads,
                started,
                runtime_version=exe_check["version"],
            )

        py_info = self.detect_python_binding()
        if py_info.get("installed") and not py_info.get("error"):
            return self._run_python_inference(model_path, model_id, request, effective_threads, started)

        return InferenceResponse(
            ok=False,
            backend="llama.cpp",
            model_id=model_id,
            text="",
            unavailable=True,
            validation_status="missing_executable",
            failure_category="missing_executable",
            duration_ms=int((time.monotonic() - started) * 1000),
            error=(
                "llama.cpp runtime not installed (checked llama-cli, llama-completion, llama-simple, main, "
                "and llama_cpp python package). Install llama.cpp or set ZERO_LLAMA_BIN."
            ),
        )

    @staticmethod
    def _classify_cli_failure(stderr: str) -> str:
        low = stderr.lower()
        if any(tok in low for tok in ("unknown architecture", "unsupported architecture", "arch not supported")):
            return "incompatible_architecture"
        if any(tok in low for tok in ("bad magic", "not a gguf", "invalid gguf", "corrupt")):
            return "invalid_gguf_file"
        if any(tok in low for tok in ("out of memory", "cannot allocate", "bad_alloc", "oom")):
            return "insufficient_ram"
        return "model_loading_failed"

    def _run_cli_inference(
        self,
        binary: str,
        model_path: Path,
        model_id: str,
        request: InferenceRequest,
        threads: int,
        started: float,
        runtime_version: str | None = None,
    ) -> InferenceResponse:
        combined_prompt = (
            f"System:\n{request.system_prompt.strip()}\n\nUser:\n{request.prompt.strip()}\n\nAssistant:\n"
            if request.system_prompt.strip()
            else request.prompt.strip()
        )
        cmd = [
            binary,
            "-m",
            str(model_path),
            "-c",
            str(max(256, request.context_length)),
            "-n",
            str(max(16, request.max_tokens)),
            "-t",
            str(threads),
            "--temp",
            f"{request.temperature:.2f}",
            "--no-display-prompt",
            "-p",
            combined_prompt,
        ]
        ram_before = _read_mem_available_mb()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.config.root_dir),
                capture_output=True,
                text=True,
                timeout=max(1, request.timeout_seconds),
                shell=False,
                check=False,
            )
            ram_after = _read_mem_available_mb()
            ram_delta = (ram_before - ram_after) if (ram_before is not None and ram_after is not None) else None
            ram_usage = {
                "ram_available_before_mb": ram_before,
                "ram_available_after_mb": ram_after,
                "ram_delta_mb": ram_delta,
                "children_peak_rss_mb": _read_child_peak_rss_mb(),
            }
            duration_ms = int((time.monotonic() - started) * 1000)
            if proc.returncode != 0:
                stderr_snip = proc.stderr.strip()[:500]
                category = self._classify_cli_failure(stderr_snip)
                return InferenceResponse(
                    ok=False,
                    backend="llama.cpp",
                    model_id=model_id,
                    text="",
                    duration_ms=duration_ms,
                    validation_status=category,
                    failure_category=category,
                    ram_usage=ram_usage,
                    error=f"llama.cpp exited with code {proc.returncode}: {stderr_snip}",
                )
            output_text = proc.stdout.strip()
            if not output_text:
                return InferenceResponse(
                    ok=False,
                    backend="llama.cpp",
                    model_id=model_id,
                    text="",
                    duration_ms=duration_ms,
                    validation_status="model_loading_failed",
                    failure_category="model_loading_failed",
                    ram_usage=ram_usage,
                    error="llama.cpp exited 0 but returned empty output.",
                )
            token_est = max(1, len(output_text.split()))
            return InferenceResponse(
                ok=True,
                backend="llama.cpp",
                model_id=model_id,
                text=output_text,
                tokens_generated=token_est,
                duration_ms=duration_ms,
                validation_status="genuine_inference_ok",
                failure_category=None,
                ram_usage=ram_usage,
                metadata={
                    "binary": binary,
                    "runtime_version": runtime_version,
                    "threads": threads,
                    "context_length": request.context_length,
                    "hardware": "cpu",
                },
            )
        except subprocess.TimeoutExpired:
            ram_after = _read_mem_available_mb()
            return InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model_id,
                text="",
                duration_ms=int((time.monotonic() - started) * 1000),
                validation_status="inference_timeout",
                failure_category="inference_timeout",
                ram_usage={"ram_available_before_mb": ram_before, "ram_available_after_mb": ram_after},
                error=f"llama.cpp inference timed out after {request.timeout_seconds}s.",
            )
        except OSError as exc:
            return InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model_id,
                text="",
                unavailable=True,
                duration_ms=int((time.monotonic() - started) * 1000),
                validation_status="missing_executable",
                failure_category="missing_executable",
                error=f"Failed to execute llama.cpp binary: {exc}",
            )

    def _run_python_inference(
        self,
        model_path: Path,
        model_id: str,
        request: InferenceRequest,
        threads: int,
        started: float,
    ) -> InferenceResponse:
        ram_before = _read_mem_available_mb()
        try:
            import llama_cpp  # type: ignore[import-not-found]

            llm = llama_cpp.Llama(
                model_path=str(model_path),
                n_ctx=max(256, request.context_length),
                n_threads=threads,
                verbose=False,
            )
            messages = []
            if request.system_prompt.strip():
                messages.append({"role": "system", "content": request.system_prompt.strip()})
            messages.append({"role": "user", "content": request.prompt.strip()})
            out = llm.create_chat_completion(
                messages=messages,
                max_tokens=max(16, request.max_tokens),
                temperature=request.temperature,
            )
            ram_after = _read_mem_available_mb()
            text = out["choices"][0]["message"]["content"].strip()
            tokens = int(out.get("usage", {}).get("completion_tokens", len(text.split())))
            return InferenceResponse(
                ok=True,
                backend="llama_cpp_python",
                model_id=model_id,
                text=text,
                tokens_generated=tokens,
                duration_ms=int((time.monotonic() - started) * 1000),
                validation_status="genuine_inference_ok",
                failure_category=None,
                ram_usage={
                    "ram_available_before_mb": ram_before,
                    "ram_available_after_mb": ram_after,
                    "ram_delta_mb": (ram_before - ram_after) if (ram_before and ram_after) else None,
                },
                metadata={"threads": threads, "context_length": request.context_length, "hardware": "cpu"},
            )
        except Exception as exc:
            err = str(exc)
            category = self._classify_cli_failure(err)
            return InferenceResponse(
                ok=False,
                backend="llama_cpp_python",
                model_id=model_id,
                text="",
                duration_ms=int((time.monotonic() - started) * 1000),
                validation_status=category,
                failure_category=category,
                error=f"llama_cpp inference error: {err}",
            )
