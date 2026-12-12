"""Regression tests for ZERO v2.0.1 Phase 2 — Packaging, Metadata, Permissions & HTML Escaping."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = STUDIO_ROOT.parent
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from cli.main import build_parser, main
from core.config import load_config
from world.architecture_studio import ArchitectureStudioPro


class TestV201Phase2SecurityPackaging(unittest.TestCase):
    def test_pyproject_version_and_complete_package_discovery(self) -> None:
        pyproject_path = STUDIO_ROOT / "pyproject.toml"
        data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        self.assertEqual(data["project"]["version"], "2.0.1")

        includes = set(data["tool"]["setuptools"]["packages"]["find"]["include"])
        expected_packages = {
            "cli*",
            "core*",
            "agents*",
            "communication*",
            "memory*",
            "audio*",
            "character*",
            "director*",
            "factory*",
            "learning*",
            "world*",
            "quality*",
            "integrations*",
        }
        self.assertTrue(expected_packages.issubset(includes))
        pkg_data = data["tool"]["setuptools"]["package-data"]
        self.assertIn("migrations/*.sql", pkg_data.get("memory", []))
        self.assertIn("prompts/*.md", pkg_data.get("agents", []))

    def test_sbom_and_runtime_version_are_2_0_1(self) -> None:
        sbom = json.loads((STUDIO_ROOT / "sbom.json").read_text(encoding="utf-8"))
        self.assertEqual(sbom["metadata"]["component"]["version"], "2.0.1")
        cfg = load_config(root_override=STUDIO_ROOT)
        self.assertEqual(cfg.version, "2.0.1")
        readme_text = (STUDIO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("v2.0.1", readme_text)
        pkg_json_path = WORKSPACE_ROOT / "package.json"
        if pkg_json_path.is_file():
            pkg_json = json.loads(pkg_json_path.read_text(encoding="utf-8"))
            self.assertEqual(pkg_json["version"], "2.0.1")

    def test_cli_launchers_are_executable_and_report_version(self) -> None:
        studio_launcher = STUDIO_ROOT / "zero"
        root_launcher = WORKSPACE_ROOT / "zero"
        self.assertTrue(studio_launcher.is_file())
        self.assertTrue(os.access(studio_launcher, os.X_OK))
        if root_launcher.is_file():
            self.assertTrue(os.access(root_launcher, os.X_OK))

        for launcher in ([studio_launcher, root_launcher] if root_launcher.is_file() else [studio_launcher]):
            proc = subprocess.run(
                [str(launcher), "--version"],
                cwd="/tmp",
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("2.0.1", proc.stdout + proc.stderr)

    def test_director_produce_alias_supported_in_parser(self) -> None:
        parser = build_parser()
        ns = parser.parse_args(["director", "produce", "Create an educational video"])
        self.assertEqual(ns.command, "director")
        self.assertEqual(ns.director_cmd, "produce")
        self.assertEqual(ns.request_text, "Create an educational video")

    def test_backend_cli_validates_ranges_and_lengths(self) -> None:
        invalid_invocations = [
            ["--json", "arch", "demo", "--floors", "99"],
            ["--json", "arch", "demo", "--floors", "2", "--active-floor", "5"],
            ["--json", "shorts", "generate", "PRJ-1234", "--count", "0"],
            ["--json", "logs", "--limit", "0"],
            ["--json", "music", "compose", "Theme", "--duration", "999"],
            ["--json", "ai", "infer", "model", "prompt", "--temp", "9.9"],
            ["--json", "memory", "search", "x" * 2100],
            ["--json", "project", "show", "../escape"],
        ]
        for argv in invalid_invocations:
            rc = main(argv)
            self.assertEqual(rc, 2, f"Expected backend validation rejection for {argv}")

    def test_gitignore_excludes_runtime_databases_auth_and_builds(self) -> None:
        gitignore_text = (STUDIO_ROOT / ".gitignore").read_text(encoding="utf-8")
        for entry in (".venv/", "__pycache__/", "node_modules/", "dist/", "build/", "*.db", "*.db-wal", "*.db-shm", ".zero_bridge_auth.json"):
            self.assertIn(entry, gitignore_text)

    def test_architecture_studio_html_escapes_untrusted_inputs(self) -> None:
        arch = ArchitectureStudioPro()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "arch_xss"
            spec = arch.generate_presentation(
                root_dir=root,
                outputs_dir=out_dir,
                project_name='<script>alert("xss")</script>',
                floors=2,
                unit="m",
                lighting_mode="day",
            )
            html_file = root / spec["presentation_html_path"]
            rendered = html_file.read_text(encoding="utf-8")
            self.assertNotIn('<script>alert("xss")</script>', rendered)
            self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;", rendered)

            injected_spec = {
                **spec,
                "unit": 'm" onmouseover="alert(1)',
                "lighting_mode": "<svg onload=alert(1)>",
                "floors": [
                    {
                        "floor_number": 1,
                        "program": '<img src=x onerror="alert(2)">',
                        "area_sqm": 100,
                        "area_sqft": 1076.4,
                    }
                ],
                "reference_comparison": {
                    **spec["reference_comparison"],
                    "missing": ['<b><script>evil()</script></b>'],
                    "client_approval": {"status": '<iframe src="evil">'},
                },
            }
            hardened = arch._render_static_presentation_html(injected_spec)
            self.assertNotIn("<script>", hardened)
            self.assertNotIn("<svg onload", hardened)
            self.assertNotIn("<img src=x", hardened)
            self.assertNotIn("<iframe ", hardened)
            self.assertIn("&lt;script&gt;evil()&lt;/script&gt;", hardened)

    def test_all_declared_packages_have_init_and_migrations(self) -> None:
        pyproject_data = tomllib.loads((STUDIO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        includes = pyproject_data["tool"]["setuptools"]["packages"]["find"]["include"]
        for pattern in includes:
            pkg_name = pattern.rstrip("*")
            pkg_dir = STUDIO_ROOT / pkg_name
            self.assertTrue(pkg_dir.is_dir(), f"Missing declared package dir: {pkg_name}")
            self.assertTrue((pkg_dir / "__init__.py").is_file(), f"Missing __init__.py in {pkg_name}")
            mod = __import__(pkg_name)
            self.assertIsNotNone(mod)

        migrations = sorted((STUDIO_ROOT / "memory" / "migrations").glob("*.sql"))
        self.assertGreaterEqual(len(migrations), 4)


if __name__ == "__main__":
    unittest.main()
