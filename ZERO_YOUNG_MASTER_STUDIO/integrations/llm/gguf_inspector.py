"""Pure-Python GGUF binary header parser and RAM footprint estimator."""

from __future__ import annotations

import hashlib
import re
import struct
from pathlib import Path
from typing import Any, BinaryIO

GGUF_MAGIC = b"GGUF"
GGUF_VALUE_FORMATS: dict[int, tuple[str, int]] = {
    0: ("<B", 1),   # UINT8
    1: ("<b", 1),   # INT8
    2: ("<H", 2),   # UINT16
    3: ("<h", 2),   # INT16
    4: ("<I", 4),   # UINT32
    5: ("<i", 4),   # INT32
    6: ("<f", 4),   # FLOAT32
    7: ("<?", 1),   # BOOL
    10: ("<Q", 8),  # UINT64
    11: ("<q", 8),  # INT64
    12: ("<d", 8),  # FLOAT64
}

QUANT_HINT_RE = re.compile(r"(Q[2-8]_[A-Z0-9_]+|F16|F32|BF16|IQ[1-4]_[A-Z]+)", re.IGNORECASE)


class GgufFormatError(ValueError):
    """Raised when a model file is missing or does not have a valid GGUF header."""


def _read_exact(fp: BinaryIO, count: int) -> bytes:
    data = fp.read(count)
    if len(data) != count:
        raise GgufFormatError("Unexpected end of file while reading GGUF header.")
    return data


def _read_gguf_string(fp: BinaryIO, max_len: int = 16384) -> str:
    (length,) = struct.unpack("<Q", _read_exact(fp, 8))
    if length > max_len:
        raise GgufFormatError(f"GGUF string length {length} exceeds safety limit {max_len}.")
    raw = _read_exact(fp, length)
    return raw.decode("utf-8", errors="replace")


def _read_gguf_value(fp: BinaryIO, vtype: int, depth: int = 0) -> Any:
    if depth > 4:
        raise GgufFormatError("GGUF metadata nesting too deep.")
    if vtype in GGUF_VALUE_FORMATS:
        fmt, size = GGUF_VALUE_FORMATS[vtype]
        return struct.unpack(fmt, _read_exact(fp, size))[0]
    if vtype == 8:  # STRING
        return _read_gguf_string(fp)
    if vtype == 9:  # ARRAY
        (elem_type, count) = struct.unpack("<IQ", _read_exact(fp, 12))
        if count > 4096:
            # Skip oversized arrays (e.g., tokenizer vocab) cleanly without blowing RAM
            if elem_type in GGUF_VALUE_FORMATS:
                _, elem_size = GGUF_VALUE_FORMATS[elem_type]
                fp.seek(elem_size * count, 1)
                return f"<array[{count}]>"
            if elem_type == 8:
                for _ in range(count):
                    (slen,) = struct.unpack("<Q", _read_exact(fp, 8))
                    fp.seek(slen, 1)
                return f"<string_array[{count}]>"
            raise GgufFormatError(f"Unsupported large GGUF array element type {elem_type}.")
        return [_read_gguf_value(fp, elem_type, depth + 1) for _ in range(count)]
    raise GgufFormatError(f"Unknown GGUF metadata value type: {vtype}")


def estimate_ram_mb(file_size_bytes: int, context_length: int) -> int:
    """Estimate Termux/Linux RAM requirement in MB for model weights + KV cache."""
    weights_mb = max(64, int((file_size_bytes / (1024 * 1024)) * 1.25))
    kv_cache_mb = max(32, int((context_length / 2048) * 192))
    return weights_mb + kv_cache_mb


def compute_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def inspect_gguf_file(path: Path) -> dict[str, Any]:
    """Validate and inspect a local .gguf file header and compute RAM estimates."""
    resolved = path.resolve()
    if not resolved.is_file():
        raise GgufFormatError(f"Model file does not exist: {resolved}")

    file_size = resolved.stat().st_size
    if file_size < 24:
        raise GgufFormatError(f"File too small to be a valid GGUF model: {resolved}")

    with resolved.open("rb") as fp:
        magic = _read_exact(fp, 4)
        if magic != GGUF_MAGIC:
            raise GgufFormatError(
                f"Invalid GGUF magic header in {resolved.name}: expected b'GGUF', got {magic!r}"
            )
        (version,) = struct.unpack("<I", _read_exact(fp, 4))
        if version not in (2, 3):
            raise GgufFormatError(f"Unsupported GGUF version {version}; expected 2 or 3.")
        tensor_count, kv_count = struct.unpack("<QQ", _read_exact(fp, 16))

        kv_meta: dict[str, Any] = {}
        max_kv_inspect = min(kv_count, 64)
        for _ in range(max_kv_inspect):
            key = _read_gguf_string(fp)
            (vtype,) = struct.unpack("<I", _read_exact(fp, 4))
            val = _read_gguf_value(fp, vtype)
            if isinstance(val, (str, int, float, bool)):
                kv_meta[key] = val

    arch = str(kv_meta.get("general.architecture", "unknown"))
    model_name = str(kv_meta.get("general.name", resolved.stem))
    ctx_key = f"{arch}.context_length" if arch != "unknown" else "llama.context_length"
    context_length = int(kv_meta.get(ctx_key, kv_meta.get("llama.context_length", 2048)))
    quant_match = QUANT_HINT_RE.search(resolved.name)
    quantization = quant_match.group(1).upper() if quant_match else "GGUF"

    supported_arches = {
        "llama", "llama4", "qwen", "qwen2", "qwen2moe", "qwen3", "mistral", "mixtral",
        "gemma", "gemma2", "gemma3", "phi", "phi2", "phi3", "starcoder2", "deepseek",
        "deepseek2", "command-r", "internlm2", "falcon", "mpt", "gpt2", "olmo", "olmo2",
        "granite", "smollm", "unknown",
    }

    return {
        "file_path": str(resolved),
        "file_name": resolved.name,
        "format": "gguf",
        "gguf_version": version,
        "tensor_count": tensor_count,
        "has_weights": tensor_count > 0,
        "metadata_kv_count": kv_count,
        "architecture": arch,
        "architecture_supported": arch.lower() in supported_arches,
        "model_name": model_name,
        "quantization": quantization,
        "context_length": context_length,
        "file_size_bytes": file_size,
        "estimated_ram_mb": estimate_ram_mb(file_size, context_length),
        "sha256": compute_sha256(resolved),
        "extracted_kv": kv_meta,
    }
