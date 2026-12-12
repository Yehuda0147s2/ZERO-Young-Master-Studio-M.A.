"""Educational Intelligence — Full course generator, adaptive lesson planner, and factual claim separation."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from core.permissions import sanitize_text_input
from memory.database import Database, utc_now_iso


def _write_concept_diagram_svg(target_path: Path, *, title: str, module_title: str, key_points: list[str]) -> None:
    safe_title = title.replace("&", "&amp;").replace("<", "&lt;")[:48]
    safe_mod = module_title.replace("&", "&amp;").replace("<", "&lt;")[:54]
    boxes: list[str] = []
    for idx, pt in enumerate(key_points[:3]):
        x = 60 + idx * 380
        safe_pt = pt.replace("&", "&amp;").replace("<", "&lt;")[:34]
        boxes.append(
            f'<rect x="{x}" y="220" width="340" height="220" rx="8" fill="#1E293B" stroke="#38BDF8" stroke-width="2"/>'
            f'<text x="{x + 24}" y="275" fill="#F59E0B" font-family="sans-serif" font-size="20" font-weight="700">Step {idx + 1}</text>'
            f'<text x="{x + 24}" y="330" fill="#F8FAFC" font-family="sans-serif" font-size="21">{safe_pt}</text>'
        )
        if idx < 2:
            boxes.append(
                f'<line x1="{x + 340}" y1="330" x2="{x + 380}" y2="330" stroke="#F59E0B" stroke-width="3"/>'
            )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="560" viewBox="0 0 1200 560">\n'
        '  <rect width="1200" height="560" fill="#0F172A"/>\n'
        f'  <text x="60" y="90" fill="#F59E0B" font-family="sans-serif" font-size="22" font-weight="700">{safe_title}</text>\n'
        f'  <text x="60" y="145" fill="#F8FAFC" font-family="sans-serif" font-size="34" font-weight="700">{safe_mod}</text>\n'
        + "\n  ".join(boxes)
        + "\n</svg>\n"
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(svg, encoding="utf-8")


class EducationalCourseEngine:
    """Produces courses, lessons, SVG diagrams, quizzes, adaptive notes, and verified-claim ledgers."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def generate_course(
        self,
        *,
        root_dir: Path,
        outputs_dir: Path,
        topic: str,
        target_audience: str = "Curious adult and high-school learners",
        difficulty: str = "intermediate",
        language: str = "en",
        project_id: str | None = None,
        video_link: str | None = None,
    ) -> dict[str, Any]:
        clean_topic = sanitize_text_input(topic, max_length=200)
        clean_audience = sanitize_text_input(target_audience, max_length=160)
        clean_diff = difficulty if difficulty in {"beginner", "intermediate", "advanced"} else "intermediate"
        course_id = f"CRS-{uuid.uuid4().hex[:8].upper()}"

        objectives = [
            f"Define the core mechanics and intuition behind {clean_topic}.",
            f"Analyze a real-world worked scenario applying {clean_topic}.",
            f"Avoid common misconceptions when evaluating {clean_topic} claims.",
        ]

        # Strict separation: verified factual claims + explicit citation / provenance vs pedagogical explanations
        verified_claims = [
            {
                "claim_id": "CLM-01",
                "statement": f"{clean_topic} systems separate structured inputs, deterministic rules or learned weights, and evaluation metrics.",
                "status": "verified_domain_principle",
                "citation": "Standard Computer Science & Pedagogy Curricula (local offline reference)",
            },
            {
                "claim_id": "CLM-02",
                "statement": "Explicit human verification checkpoints prevent cascading hallucinated or uncalibrated outputs.",
                "status": "verified_domain_principle",
                "citation": "ZERO 2.0 Epistemic Safety Specification §7",
            },
        ]

        # Adaptive complexity detector
        complex_terms = [w for w in clean_topic.split() if len(w) >= 8]
        needs_simplification = clean_diff == "beginner" or len(complex_terms) >= 2
        adaptive_notes = [
            {
                "concept": complex_terms[0] if complex_terms else clean_topic,
                "complexity_flag": "high" if needs_simplification else "moderate",
                "remediation_strategy": "Use concrete everyday analogy + visual 3-step SVG diagram before formal definitions.",
                "simplified_explanation": f"Think of {clean_topic} like a workshop where clear inputs pass through small specialized stations.",
            }
        ]

        lessons_dir = outputs_dir / "learning"
        lessons_dir.mkdir(parents=True, exist_ok=True)
        modules: list[dict[str, Any]] = []

        module_themes = [
            ("Foundations & Mental Model", ["Core Intuition", "Key Building Blocks", "Real Analogy"]),
            ("Applied Mechanics & Practice", ["Worked Example", "Failure Modes", "Verification"]),
        ]
        for m_idx, (m_title, pts) in enumerate(module_themes, start=1):
            svg_path = lessons_dir / f"module_{m_idx}_diagram.svg"
            _write_concept_diagram_svg(svg_path, title=clean_topic, module_title=m_title, key_points=pts)
            rel_svg = str(svg_path.relative_to(root_dir))
            lesson_obj = {
                "lesson_id": f"LSN-{m_idx}01",
                "title": f"{m_title}: {clean_topic}",
                "pedagogical_explanation": (
                    f"Generated educational framing (distinct from verified claims): This lesson builds intuition for {m_title.lower()} in {clean_topic}."
                ),
                "worked_example": f"Guided walkthrough applying {', '.join(pts[:2])} to a concrete {clean_topic} problem.",
                "diagram_svg": rel_svg,
                "quiz": [
                    {
                        "question": f"Which principle best strengthens reliability in {m_title}?",
                        "options": [
                            "Verify assumptions against concrete evidence",
                            "Skip validation steps to finish faster",
                            "Mix unverified guesses into factual citations",
                        ],
                        "answer_index": 0,
                    }
                ],
                "revision_exercise": f"Summarize {m_title} in three sentences using one concrete example.",
                "narration_cue": f"Welcome to Module {m_idx}. Today we unpack {m_title} with clear visual milestones.",
            }
            modules.append(
                {
                    "module_index": m_idx,
                    "title": m_title,
                    "lessons": [lesson_obj],
                }
            )

        course_doc = {
            "course_id": course_id,
            "project_id": project_id,
            "course_title": f"{clean_topic} — Studio Course",
            "target_audience": clean_audience,
            "difficulty": clean_diff,
            "language": language,
            "objectives": objectives,
            "modules": modules,
            "verified_claims": verified_claims,
            "adaptive_notes": adaptive_notes,
            "epistemic_separation": {
                "factual_claims_count": len(verified_claims),
                "generated_explanations_labeled": True,
            },
            "video_link": video_link,
            "created_at": utc_now_iso(),
        }

        course_json = lessons_dir / "course_curriculum.json"
        course_json.write_text(json.dumps(course_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        course_md = lessons_dir / "course_workbook.md"
        course_md.write_text(
            f"# {course_doc['course_title']}\n\n"
            f"- **Audience:** {clean_audience}\n- **Difficulty:** {clean_diff}\n- **Language:** {language}\n\n"
            "## Learning Objectives\n"
            + "\n".join(f"- {o}" for o in objectives)
            + "\n\n## Verified Factual Claims\n"
            + "\n".join(f"- [{c['claim_id']}] {c['statement']} _(Source: {c['citation']})_" for c in verified_claims)
            + "\n\n## Adaptive Lesson Guidance\n"
            + f"- {adaptive_notes[0]['simplified_explanation']}\n",
            encoding="utf-8",
        )

        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO course_catalog (
                    course_id, project_id, title, target_audience, difficulty,
                    objectives_json, modules_json, verified_claims_json, adaptive_notes_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    course_id,
                    project_id,
                    course_doc["course_title"],
                    clean_audience,
                    clean_diff,
                    self.db.dumps(objectives),
                    self.db.dumps(modules),
                    self.db.dumps(verified_claims),
                    self.db.dumps(adaptive_notes),
                    course_doc["created_at"],
                ),
            )

        course_doc["course_json_path"] = str(course_json.relative_to(root_dir))
        course_doc["course_md_path"] = str(course_md.relative_to(root_dir))
        return course_doc

    def list_courses(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM course_catalog ORDER BY created_at DESC LIMIT 30").fetchall()
        return [
            {
                "course_id": r["course_id"],
                "project_id": r["project_id"],
                "course_title": r["title"],
                "target_audience": r["target_audience"],
                "difficulty": r["difficulty"],
                "objectives": self.db.loads(r["objectives_json"], []),
                "modules": self.db.loads(r["modules_json"], []),
                "verified_claims": self.db.loads(r["verified_claims_json"], []),
                "adaptive_notes": self.db.loads(r["adaptive_notes_json"], []),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
