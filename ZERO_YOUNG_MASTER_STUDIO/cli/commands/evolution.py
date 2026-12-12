"""`zero evolution ...` commands for repository inspection and test execution."""

from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import run_allowlisted_command


def run_evolution_inspect(as_json: bool = False) -> int:
    config = load_config()
    root = config.root_dir
    py_files = sorted(
        p for p in root.rglob("*.py")
        if "__pycache__" not in p.parts and ".venv" not in p.parts
    )
    total_lines = 0
    parse_errors: list[str] = []
    for path in py_files:
        text = path.read_text(encoding="utf-8")
        total_lines += len(text.splitlines())
        try:
            ast.parse(text, filename=str(path))
        except SyntaxError as exc:
            parse_errors.append(f"{path.relative_to(root)}: {exc}")

    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    ai_status = orchestrator.models.get_ai_status()
    tools_count = len(orchestrator.tools.list_tools())

    git_res = run_allowlisted_command(["git", "status", "--short"], cwd=root)
    payload = {
        "version": config.version,
        "root": str(root),
        "python_files": len(py_files),
        "total_python_lines": total_lines,
        "syntax_errors": parse_errors,
        "registered_tools": tools_count,
        "ai_runtime_available": ai_status["runtime"]["available"],
        "models_registered": ai_status["models_registered"],
        "git_available": git_res.returncode == 0,
        "git_status_summary": git_res.stdout.strip().splitlines()[:20] if git_res.returncode == 0 else [],
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"ZERO EVOLUTION Repository Inspection (v{config.version}):")
        print(f"  Python modules : {len(py_files)} files ({total_lines} lines)")
        print(f"  Syntax errors  : {len(parse_errors)}")
        print(f"  Tools / Models : {tools_count} tools | {ai_status['models_registered']} models (llama.cpp available={ai_status['runtime']['available']})")
        print(f"  Git repository : {'connected' if git_res.returncode == 0 else 'not initialized'}")
    return 0 if not parse_errors else 1


def run_evolution_test(as_json: bool = False) -> int:
    config = load_config()
    tests_dir = config.root_dir / "tests"
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(tests_dir), top_level_dir=str(config.root_dir))
    stream = None
    runner = unittest.TextTestRunner(verbosity=1 if as_json else 2)
    if as_json:
        import io
        stream = io.StringIO()
        runner = unittest.TextTestRunner(stream=stream, verbosity=1)
    result = runner.run(suite)
    payload = {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "passed": result.wasSuccessful(),
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    return 0 if result.wasSuccessful() else 1
