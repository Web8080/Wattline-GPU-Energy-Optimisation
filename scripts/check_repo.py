# Author: Victor Ibhafidon
# Purpose: Repository checks for script headers, excluded wording, data model drift and product documents before every push.
# Connections: Run by CI (.github/workflows/ci.yml) and manually before commits; calls scripts/generate_data_model.py --check and verifies README table of contents against docs/.
"""Fail if headers, wording, data model, PRD documents, table of contents or system design diagrams drift."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = ["bastion", "interview", "portfolio", "co-authored", "collaborat"]
# Process-diary phrases. Short technical writing only.
BANNED = [
    "build week", "finish gate", "christmas", "directed by", "prd audit",
    "deliverables checklist", "direct-upload redeploy was blocked",
    "day 1", "day 2", "day 3", "day 4", "prd-standard",
]
HEADER_FIELDS = ["Author: Victor Ibhafidon", "Purpose:", "Connections:"]
SCRIPT_SUFFIXES = {".py", ".js", ".sh"}
TEXT_SUFFIXES = {".py", ".js", ".md", ".html", ".css", ".yml", ".yaml", ".json", ".toml", ".svg", ".dbml"}
PRD_DOCS = [
    "docs/01-product-definition.md",
    "docs/02-business-case.md",
    "docs/03-scope.md",
    "docs/04-users-and-workflows.md",
    "docs/05-functional-requirements.md",
    "docs/06-ux-and-ui.md",
    "docs/07-data-model.md",
    "docs/08-system-design.md",
    "docs/09-integrations.md",
    "docs/10-ai-and-ml-strategy.md",
    "docs/11-security-privacy-compliance.md",
    "docs/12-non-functional-requirements.md",
    "docs/13-analytics-and-measurement.md",
    "docs/14-delivery-plan.md",
    "docs/15-testing-and-acceptance.md",
    "docs/16-launch-and-operations.md",
    "docs/17-appendices.md",
]


def main() -> int:
    problems: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or ".git" in path.parts or path.suffix not in TEXT_SUFFIXES:
            continue
        if path.name in ("check_repo.py", "data.json"):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        lowered = text.lower()
        for word in EXCLUDED:
            if word in lowered:
                problems.append(f"{path.relative_to(ROOT)}: excluded wording '{word}'")
        for phrase in BANNED:
            if phrase in lowered:
                problems.append(f"{path.relative_to(ROOT)}: process-diary phrase '{phrase}'")
        if "\u2014" in text:
            problems.append(f"{path.relative_to(ROOT)}: em dash found")
        if path.suffix in SCRIPT_SUFFIXES:
            head = "\n".join(text.splitlines()[:8])
            for field in HEADER_FIELDS:
                if field not in head:
                    problems.append(f"{path.relative_to(ROOT)}: header missing '{field}'")
    drift = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "generate_data_model.py"), "--check"],
        capture_output=True, text=True,
    )
    if drift.returncode != 0:
        problems.append(drift.stdout.strip() or drift.stderr.strip())
    problems.extend(check_documents())
    if problems:
        print("\n".join(problems))
        return 1
    print("repo checks passed: headers present, no excluded wording, no em dashes, "
          "data model in sync, documents and table of contents complete, "
          "HLD and LLD diagrams present")
    return 0


def check_documents() -> list[str]:
    """Check product documents, table of contents and system design diagrams."""
    problems: list[str] = []
    for doc in PRD_DOCS:
        if not (ROOT / doc).is_file():
            problems.append(f"document missing: {doc}")
    readme_path = ROOT / "README.md"
    if not readme_path.is_file():
        return problems + ["README.md missing"]
    readme = readme_path.read_text(encoding="utf-8")
    lines = readme.splitlines()
    picture = next((i for i, line in enumerate(lines)
                    if "dashboard.png" in line and line.strip().startswith("![")), None)
    if picture is None:
        problems.append("README: dashboard picture not found")
        toc_start = None
    else:
        following = [line.strip() for line in lines[picture + 1:] if line.strip()]
        if not following or following[0] != "## Table of contents":
            problems.append("README: table of contents must immediately follow the dashboard picture")
        toc_start = next((i for i, line in enumerate(lines)
                          if line.strip() == "## Table of contents"), None)
    if toc_start is not None:
        toc_lines = []
        for line in lines[toc_start + 1:]:
            if line.startswith("## "):
                break
            toc_lines.append(line)
        toc = "\n".join(toc_lines)
        for doc in PRD_DOCS:
            if f"]({doc})" not in toc:
                problems.append(f"README table of contents does not link {doc}")
        for target in re.findall(r"\]\((docs/[^)#]+)\)", toc):
            if not (ROOT / target).is_file():
                problems.append(f"README table of contents link broken: {target}")
    for heading in ("## Quick start", "## Honest limitations",
                    "## Roadmap", "## Contributing and support"):
        if heading not in readme:
            problems.append(f"README: {heading[3:]} section missing")
    if "## System design" not in readme:
        problems.append("README: System design section missing")
    if "flowchart" not in readme:
        problems.append("README: High-Level Design Mermaid flowchart missing")
    if "classDiagram" not in readme:
        problems.append("README: Low-Level Design Mermaid classDiagram missing")
    return problems


if __name__ == "__main__":
    sys.exit(main())
