"""Guard the delivered notebook and cached results against source drift."""

import csv
import ast
import base64
import io
import json
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_cached_experiments_match_model_fingerprint_and_data_hash():
    from scripts.refresh_experiments import data_digest, fingerprint
    metadata = json.loads((ROOT / "reports/experiment_metadata.json").read_text())
    assert metadata["model_sha256"] == fingerprint()
    assert metadata["data_sha256"] == data_digest(ROOT / "reports/experiment_rows.csv")


def test_csv_digest_survives_git_line_ending_conversion(tmp_path):
    from scripts.refresh_experiments import data_digest
    path = tmp_path / "sample.csv"
    path.write_bytes(b"id,wait\r\n1,12\r\n")
    expected = data_digest(path)
    path.write_bytes(b"id,wait\n1,12\n")
    assert data_digest(path) == expected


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
    bootstrap = next("".join(c["source"]) for c in nb["cells"]
                     if "".join(c["source"]).startswith("# Import the submitted package"))
    encoded = next(node.args[0].value for node in ast.walk(ast.parse(bootstrap))
                   if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                   and node.func.attr == "b64decode")
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(encoded))) as archive:
        for path in (ROOT / "src/tollplaza").glob("*.py"):
            assert archive.read("tollplaza/" + path.name).decode() == path.read_text(encoding="utf-8")
    assert any("event_graph_handdrawn.jpg" in c.get("attachments", {}) for c in nb["cells"])
    assert any("event_graph_complete.png" in c.get("attachments", {}) for c in nb["cells"])
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            assert cell["execution_count"] is not None
            assert not any(out["output_type"] == "error" for out in cell["outputs"])
    assert nb["metadata"]["execution_validation"]["isolated_without_project_package"]


def test_design_matrix_matches_days_and_actual_layouts():
    from scripts.refresh_experiments import read_rows
    from tollplaza.experiments import scenario_grid, confidence_interval
    rows, _ = read_rows()
    with (ROOT / "reports/design_matrix.csv").open(newline="") as stream:
        matrix = list(csv.DictReader(stream))
    grid = {sc["scenario"]: sc for sc in scenario_grid()}
    assert len(matrix) == len(grid) == 18
    assert {r["scenario"] for r in matrix} == grid.keys()
    for row in matrix:
        config = grid[row["scenario"]]
        for key in ("num_manual", "num_etc", "num_hybrid"):
            assert int(row[key]) == config[key]
        days = [r for r in rows if r["scenario"] == row["scenario"]]
        assert len(days) == int(row["n"])
        for day in days:
            assert day["total_arrivals"] == day["total_served"]
            day["avg_system_time_all"] = sum(
                day[f"avg_system_time_{kind}"] * day[f"completed_{kind}"]
                for kind in ("manual", "etc")
            ) / day["total_served"]
        for metric in ("avg_wait_manual", "avg_wait_etc", "avg_vehicles_inside",
                       "max_total_queue", "frac_wait_over_120_all", "avg_system_time_all"):
            interval = confidence_interval([r[metric] for r in days])
            assert float(row[metric]) == pytest.approx(interval["mean"])
            assert float(row[metric + "_hw"]) == pytest.approx(interval["half_width"])
