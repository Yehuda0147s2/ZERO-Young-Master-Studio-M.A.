"""Security boundaries, path traversal prevention, and restricted command allowlists."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Iterable


class SecurityViolationError(ValueError):
    """Raised when an operation violates path, input, or command security boundaries."""


ALLOWED_COMMANDS: frozenset[str] = frozenset(
    {
        "git",
        "python3",
        "pytest",
        "ruff",
        "mypy",
        "ffmpeg",
    }
)

SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def validate_identifier(value: str, label: str = "identifier") -> str:
    """Ensure IDs and slugs contain no path separators, null bytes, or shell characters."""
    if not isinstance(value, str) or not SAFE_IDENTIFIER_RE.match(value):
        raise SecurityViolationError(
            f"Invalid {label}: {value!r}. Must match {SAFE_IDENTIFIER_RE.pattern}."
        )
    return value


def resolve_confined_path(base_dir: Path, relative_or_child: str | Path) -> Path:
    """Resolve a path and enforce strict confinement within base_dir."""
    base_resolved = base_dir.resolve()
    candidate = Path(relative_or_child)
    if candidate.is_absolute():
        resolved = candidate.resolve()
    else:
        resolved = (base_resolved / candidate).resolve()

    if resolved == base_resolved:
        return resolved

    base_str = str(base_resolved)
    resolved_str = str(resolved)
    prefix = base_str if base_str.endswith("/") else base_str + "/"
    if not resolved_str.startswith(prefix):
        raise SecurityViolationError(
            f"Path traversal blocked: {relative_or_child!r} escapes {base_resolved}"
        )
    return resolved


def sanitize_text_input(text: str, max_length: int = 1000) -> str:
    """Strip control characters and enforce bounded length on user text inputs."""
    if not isinstance(text, str):
        raise SecurityViolationError("Input must be a string.")
    cleaned = "".join(ch for ch in text if ch == "\n" or ch == "\t" or ord(ch) >= 32).strip()
    if not cleaned:
        raise SecurityViolationError("Input text must not be empty.")
    if len(cleaned) > max_length:
        raise SecurityViolationError(f"Input exceeds maximum length of {max_length} characters.")
    return cleaned


def run_allowlisted_command(
    args: Iterable[str],
    cwd: Path,
    timeout_seconds: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Execute a restricted allowlisted command with shell=False."""
    arg_list = list(args)
    if not arg_list:
        raise SecurityViolationError("Command argument list cannot be empty.")

    binary = Path(arg_list[0]).name
    if binary not in ALLOWED_COMMANDS:
        raise SecurityViolationError(
            f"Command {binary!r} is not on the restricted allowlist: {sorted(ALLOWED_COMMANDS)}"
        )

    return subprocess.run(
        arg_list,
        cwd=str(cwd.resolve()),
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        shell=False,
        check=False,
    )
