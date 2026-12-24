"""Generate Cursor rules from the harness role prompts.

Reads:  harness/agents/*.md, harness/skills/*/SKILL.md
Writes: .cursor/rules/*.mdc  (Cursor rule files with frontmatter)

Run from the framework root:   python tools/gen_cursor_rules.py
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "harness" / "agents"
OUT = ROOT / ".cursor" / "rules"
SKILLS_SRC = ROOT / "harness" / "skills"

ROOT_DESC = "Harness root contract - read AGENTS.md and follow role/workflow rules."

ROLES = {
    "manager":         {"globs": "docs/**, memory/**"},
    "senior-database": {"globs": "**/migrations/**, **/db.py, **/models.py"},
    "senior-dev":      {"globs": "**/routes/**, **/services/**, src/**, app/**"},
    "senior-design":   {"globs": "src/**, app/**, web/**"},
    "qa-qc":          {"globs": "**/tests/**, **/*.test.*"},
    "devops":          {"globs": "scripts/**, .github/**, Dockerfile, .env.example"},
    # Delivery team (harness/workflows/team.md). dev and qa have no fixed
    # paths (the task / TC file names them), so they are description-matched.
    "product": {"globs": ".team/stories/**"},
    "lead":    {"globs": ".team/tasks/**"},
    "pm":      {"globs": ".team/board.md, .team/decision.md"},
    "qalead":  {"globs": ".team/testcases/**"},
    "dev":     {"globs": ""},
    "qa":      {"globs": ""},
}


def en_section(text: str) -> str:
    parts = re.split(r"\n---\n", text, maxsplit=1)
    return parts[0]


def render_mdc(description, globs, always_apply, body, slug):
    fm = "---\n"
    fm += "description: " + description + "\n"
    if globs:
        fm += "globs: " + globs + "\n"
    fm += "alwaysApply: " + ("true" if always_apply else "false") + "\n"
    fm += "---\n\n"
    note = "> Auto-generated from harness/agents/" + slug + ".md by tools/gen_cursor_rules.py.\n"
    note += "> Do not edit here - edit the source and re-run the generator.\n\n"
    return fm + note + body.strip() + "\n"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    written = []

    root_body = (
        "# Harness - root rule\n\n"
        "Read AGENTS.md at the repo root. Adopt exactly one role per task, "
        "follow the matching workflow in harness/workflows/, respect the rules "
        "in harness/rules/, and keep memory/MEMORY.md updated."
    )
    (OUT / "harness.mdc").write_text(
        render_mdc(ROOT_DESC, "", True, root_body, "_root"), encoding="utf-8"
    )
    written.append("harness (root, alwaysApply)")

    for slug, meta in ROLES.items():
        src = SRC / (slug + ".md")
        if not src.exists():
            print("SKIP " + slug + ": source missing")
            continue
        body = en_section(src.read_text(encoding="utf-8"))
        first = body.strip().splitlines()[0]
        desc = first.lstrip("# ").strip() or slug
        (OUT / (slug + ".mdc")).write_text(
            render_mdc(desc, meta["globs"], False, body, slug), encoding="utf-8"
        )
        written.append(slug)

    # A skill becomes a description-matched rule that points at the source, so
    # links to its reference files keep working.
    for src in sorted(SKILLS_SRC.glob("*/SKILL.md")):
        name = src.parent.name
        found = re.search(r"^description: (.+)$", src.read_text(encoding="utf-8"), re.M)
        fm = "---\ndescription: " + (found.group(1) if found else name) + "\nalwaysApply: false\n---\n\n"
        body = "Read and follow `harness/skills/" + name + "/SKILL.md`.\n"
        (OUT / ("skill-" + name + ".mdc")).write_text(fm + body, encoding="utf-8")
        written.append("skill-" + name)

    print("Wrote " + str(len(written)) + " cursor rules: " + ", ".join(written))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
