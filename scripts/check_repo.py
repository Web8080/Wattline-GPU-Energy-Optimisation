# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Repository checks for script headers, excluded wording and data model drift before every push.
# Connections: Run by CI (.github/workflows/ci.yml) and manually before commits; calls scripts/generate_data_model.py --check.
"""Fail if a script lacks its header, excluded wording appears, or the data model drifts."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = ["bastion", "interview", "portfolio", "co-authored", "collaborat"]
HEADER_FIELDS = ["Author: Victor Ibhafidon", "Date:", "Purpose:", "Connections:"]
SCRIPT_SUFFIXES = {".py", ".js", ".sh"}
TEXT_SUFFIXES = {".py", ".js", ".md", ".html", ".css", ".yml", ".yaml", ".json", ".toml", ".svg", ".dbml"}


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
    if problems:
        print("\n".join(problems))
        return 1
    print("repo checks passed: headers present, no excluded wording, no em dashes, data model in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())
