# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Generate the README data model section and docs/data-model.dbml from the actual SQLite schema by introspection, so documentation cannot drift from the code. Run with --check to fail on drift without writing.
# Connections: Reads SCHEMA from src/wattline/store.py; writes docs/data-model.dbml and the Data model section of README.md; invoked by scripts/check_repo.py in check mode and manually after schema changes.
"""Generate Mermaid erDiagram and DBML from the Wattline schema.

Usage:
    python3 scripts/generate_data_model.py           regenerate files
    python3 scripts/generate_data_model.py --check   fail if files drift
"""
import base64
import sqlite3
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wattline.store import SCHEMA  # noqa: E402

# Logical relationships only: the schema declares no FOREIGN KEY constraints
# (verified by introspection in render()). They are enforced in application
# code, tenant isolation in Store, not by the database.
LOGICAL = [
    ("workloads", "workload_id", "workload_gpus", "workload_id", "assigned"),
    ("gpus", "gpu_id", "workload_gpus", "gpu_id", "assigned"),
    ("gpus", "gpu_id", "telemetry_samples", "gpu_id", "sampled"),
    ("energy_budgets", "budget_id", "alerts", "budget_id", "raises"),
]

SECTION_START = "## Data model"
SECTION_END = "## Core workflow state machine (drill-down)"


def introspect():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    tables = [
        r[0]
        for r in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    cols, fks = {}, {}
    for t in tables:
        cols[t] = db.execute(f"PRAGMA table_info({t})").fetchall()
        fks[t] = db.execute(f"PRAGMA foreign_key_list({t})").fetchall()
    return tables, cols, fks


def render_dbml(tables, cols):
    lines = [
        "// Author: Victor Ibhafidon",
        "// Licence: MIT",
        "// Generated from src/wattline/store.py SCHEMA by "
        "scripts/generate_data_model.py. Do not hand-edit.",
        "// Note: the SQLite schema declares no FOREIGN KEY constraints. Ref lines are logical",
        "// relationships enforced in application code (tenant isolation in Store), not by the database.",
        "",
    ]
    for t in tables:
        lines.append(f"Table {t} {{")
        for _cid, name, typ, notnull, dflt, pk in cols[t]:
            settings = []
            if pk:
                settings.append("pk")
            if name == "id" and t == "audit_events":
                settings.append("increment")
            if notnull or pk:
                settings.append("not null")
            if dflt is not None:
                settings.append(f"default: {dflt}")
            suffix = f" [{', '.join(settings)}]" if settings else ""
            lines.append(f"  {name} {typ.lower()}{suffix}")
        lines.append("}\n")
    for a, ac, b, bc, _label in LOGICAL:
        lines.append(f"Ref: {b}.{bc} > {a}.{ac}")
    return "\n".join(lines) + "\n"


def render_mermaid(tables, cols):
    fk_cols = {(c, col) for _a, _b, c, col, _label in LOGICAL}
    lines = ["erDiagram"]
    for a, _ac, b, _bc, label in LOGICAL:
        lines.append(f'    {a} ||..o{{ {b} : "{label} (logical, no FK constraint)"')
    for t in tables:
        lines.append(f"    {t} {{")
        for _cid, name, typ, notnull, dflt, pk in cols[t]:
            keys = []
            if pk:
                keys.append("PK")
            if (t, name) in fk_cols:
                keys.append("FK")
            comment = "not null" if (notnull or pk) else "nullable"
            if dflt is not None:
                comment += f", default {dflt}"
            key_text = f" {', '.join(keys)}" if keys else ""
            lines.append(f'        {typ.lower()} {name}{key_text} "{comment}"')
        lines.append("    }")
    return "\n".join(lines)


def render_section(dbml, mermaid):
    link = "https://dbdiagram.io/embed#c=" + urllib.parse.quote(
        base64.b64encode(dbml.encode()).decode()
    )
    return f"""## Data model

Generated from the actual schema in `src/wattline/store.py`, every table, column,
type and key. Dashed lines are logical relationships: the SQLite schema declares
no FOREIGN KEY constraints, tenant isolation is enforced in application code.
PostgreSQL in a customer deployment carries real foreign keys and row-level security.

[Open the interactive data model]({link}) to drag tables and zoom. The diagram is
encoded in the link itself, no account, nothing stored on a server. Source:
`docs/data-model.dbml`, regenerated from the schema, never hand-edited.
Regenerate with `python3 scripts/generate_data_model.py`; repository checks
fail if this section or the DBML drifts from the schema.

```mermaid
{mermaid}
```

"""


def apply_section(readme, section):
    start = readme.index(SECTION_START)
    end = readme.index(SECTION_END)
    return readme[:start] + section + readme[end:]


def main() -> int:
    check = "--check" in sys.argv[1:]
    tables, cols, fks = introspect()
    declared = sum(len(v) for v in fks.values())
    if declared:
        print(f"schema now declares {declared} FOREIGN KEY constraints; "
              "update LOGICAL relationships in this script before regenerating")
        return 1
    dbml = render_dbml(tables, cols)
    section = render_section(dbml, render_mermaid(tables, cols))
    dbml_path = ROOT / "docs" / "data-model.dbml"
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    expected_readme = apply_section(readme, section)
    if check:
        problems = []
        if not dbml_path.exists() or dbml_path.read_text(encoding="utf-8") != dbml:
            problems.append("docs/data-model.dbml drifts from schema; "
                            "run python3 scripts/generate_data_model.py")
        if readme != expected_readme:
            problems.append("README data model section drifts from schema; "
                            "run python3 scripts/generate_data_model.py")
        if problems:
            print("\n".join(problems))
            return 1
        print(f"data model check passed: {len(tables)} tables, "
              f"{sum(len(v) for v in cols.values())} columns, generated from schema")
        return 0
    dbml_path.write_text(dbml, encoding="utf-8")
    readme_path.write_text(expected_readme, encoding="utf-8")
    print(f"wrote docs/data-model.dbml and README data model section: "
          f"{len(tables)} tables, {sum(len(v) for v in cols.values())} columns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
