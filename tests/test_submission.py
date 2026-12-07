"""Guard the delivered notebook and cached results against source drift."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_cached_experiments_match_model_fingerprint_and_data_hash():
    from scripts.refresh_experiments import fingerprint
    metadata = json.loads((ROOT / "reports/experiment_metadata.json").read_text())
    assert metadata["model_sha256"] == fingerprint()
    assert metadata["data_sha256"] == hashlib.sha256((ROOT / "reports/experiment_rows.csv").read_bytes()).hexdigest()


def test_every_delivered_queue_meets_its_achieved_precision_target():
    pytest.importorskip("scipy")
    from scripts.refresh_experiments import read_rows
    from tollplaza.experiments import wait_precision
    rows, _ = read_rows()
    checks = wait_precision(rows)
    assert len({row["scenario"] for row in rows}) == 18
    assert len(checks) == 18 * 7  # Two classes plus five lanes in each configuration.
    assert all(check["meets_target"] for check in checks)


def test_final_notebook_bundles_graph_model_and_successfully_executed_outputs():
    nb = json.loads((ROOT / "notebooks/term_project.ipynb").read_text(encoding="utf-8"))
    modules = {c.get("metadata", {}).get("source_module") for c in nb["cells"]}
    assert {"vehicle.py", "booth.py", "plaza.py", "simulator.py", "experiments.py"} <= modules
    assert any("event_graph_complete.png" in c.get("attachments", {}) for c in nb["cells"])
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            assert cell["execution_count"] is not None
            assert not any(out["output_type"] == "error" for out in cell["outputs"])
    assert nb["metadata"]["execution_validation"]["isolated_without_project_package"]
