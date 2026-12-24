# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Generate web/data.json for the public dashboard from the Python service.
# Connections: Imports wattline.api, recommendations and benchmark; output consumed by web/app.js.
"""Regenerate the dashboard seed. Data is simulated and labelled in the UI."""
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.api import WattlineService  # noqa: E402
from wattline.benchmark import circuit_ceiling_replay  # noqa: E402
from wattline.recommendations import build_recommendations  # noqa: E402


def main() -> None:
    service = WattlineService()
    benchmark = service.run_benchmark_saved(
        {"baseline_cap_w": 700, "trial_cap_w": 550, "ceiling_kw": 4.0},
        actor="seed")
    service.replay_saved({"ceiling_kw": 4.0}, actor="seed")
    payload = {
        "generated": "24 December 2026",
        "simulated": True,
        "overview": service.overview(),
        "fleet": [asdict(s) | {"workload_class": s.workload_class.value}
                  for s in service.summaries()],
        "recommendations": [asdict(r) | {"basis": r.basis.value}
                            for r in build_recommendations(service.summaries())],
        "attribution": service.attribution_view(),
        "policy": service.policy_view(),
        "benchmark": benchmark,
        "replay": circuit_ceiling_replay(),
        "budgets": service.budgets_view(),
        "alerts": service.alerts_view(),
        "benchmark_runs": service.benchmark_runs_view(),
        "evidence": service.evidence_view(),
    }
    out = Path(__file__).resolve().parents[1] / "web" / "data.json"
    out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(f"wrote {out} ({len(payload['fleet'])} GPUs, "
          f"{len(payload['recommendations'])} recommendations)")


if __name__ == "__main__":
    main()
