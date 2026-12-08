"""Build the portable submission from the import-based experiments notebook."""

import base64
import gzip
import io
import json
import sys
import zipfile
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.refresh_experiments import DATA, data_digest, fingerprint


def bundled_package():
    """Archive the exact package sources, including relative imports."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path in sorted((ROOT / "src/tollplaza").glob("*.py")):
            entry = zipfile.ZipInfo("tollplaza/" + path.name)
            archive.writestr(entry, path.read_text(encoding="utf-8"),
                             compress_type=zipfile.ZIP_DEFLATED)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def folded_code(source):
    cell = nbformat.v4.new_code_cell(source)
    cell.metadata["jupyter"] = {"source_hidden": True}
    return cell


def main():
    metadata = json.loads((ROOT / "reports/experiment_metadata.json").read_text())
    if metadata["data_sha256"] != data_digest(DATA) or metadata["model_sha256"] != fingerprint():
        raise ValueError("Verify the scenario results before preparing the submission.")
    analysis = nbformat.read(ROOT / "notebooks/experiments.ipynb", as_version=4)
    package = bundled_package()
    payload = base64.b64encode(gzip.compress(DATA.read_bytes().replace(b"\r\n", b"\n"), mtime=0)).decode()
    cells = []
    for cell in analysis.cells:
        if "repository-export" in cell.metadata.get("tags", []):
            continue
        if cell.cell_type == "markdown" and cell.source.startswith("# Highway toll plaza experiments"):
            cell.source = cell.source.split("**Run the analysis.**")[0].rstrip()
            cell.source = cell.source.replace("# Highway toll plaza experiments",
                "# SENG 331 · Project 14\n## Highway toll plaza with mixed payment lanes\n\n"
                "**Team 29**\n\n"
                "- Nadir Efe Taşkıran — **230201049** — Animation and validation\n"
                "- Emre Alay — **230201007** — Experiments and output analysis\n"
                "- Emmanuel Alabi — **230204904** — Simulation engine and event graph")
            cell.source += ("\n\n**Run the submission.** Install SimPy, NumPy, pandas, SciPy and Matplotlib in your "
                            "Jupyter kernel, then restart and run all cells. The notebook imports its bundled copy "
                            "of the project package and includes the verified scenario data. Opening and the peak "
                            "are part of the operating day, so every replication begins empty and retains its full history.")
        elif cell.cell_type == "code" and "# BEGIN PROJECT ROOT" in cell.source:
            cells.append(folded_code(f'''# Import the submitted package even when this notebook is opened on its own.
import base64
import io
import sys
import tempfile
import zipfile
from pathlib import Path

_package_directory = tempfile.TemporaryDirectory(prefix="seng331-model-")
with zipfile.ZipFile(io.BytesIO(base64.b64decode("{package}"))) as archive:
    archive.extractall(_package_directory.name)
sys.path.insert(0, _package_directory.name)'''))
            before, after = cell.source.split("# BEGIN PROJECT ROOT", 1)
            cell.source = before + after.split("# END PROJECT ROOT", 1)[1].lstrip("\n")
        elif cell.cell_type == "code" and cell.source.startswith("RERUN = False"):
            cells.append(folded_code(f'packed_scenario_days = "{payload}"'))
            cell.source = f'''import gzip, hashlib, io
RERUN = False
grid = scenario_grid()
if RERUN:
    rows = pd.DataFrame(run_precision_experiment(grid, pilot_n=PILOT, max_n=MAX_REPS, conf=CONF))
else:
    csv_data = gzip.decompress(base64.b64decode(packed_scenario_days))
    assert hashlib.sha256(csv_data).hexdigest() == "{metadata["data_sha256"]}"
    rows = pd.read_csv(io.BytesIO(csv_data))
SCENARIO_PRECISION = pd.DataFrame(wait_precision(rows.to_dict("records"), pilot_n=PILOT, conf=CONF))
assert SCENARIO_PRECISION["meets_target"].all()
print(f"Analyzed {{len(rows)}} scenario days. All queue and class wait targets were met.")'''
        elif cell.cell_type == "markdown" and cell.source.startswith("**Common random numbers.**"):
            cell.source = cell.source.replace("regenerate it in parallel", "recompute the scenario days with the bundled simulation")
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
        cells.append(cell)

    image_name = "animation_demo.png"
    demo = nbformat.v4.new_markdown_cell(
        "## Animation and demo\n\nThe interactive viewer replays the same model. Amber vehicles pay by "
        "cash/card, blue vehicles use ETC, and the purple hybrid lane accepts both. From the extracted project "
        "run \x60python visualization/animation.py --hybrid --random-peak\x60. Choose **Go to peak** to advance "
        "through the preceding traffic. **Reset** replays the seed. The experiment fixes the peak at opening.\n\n"
        f"![Hybrid lane in the animation](attachment:{image_name})")
    demo.attachments = {image_name: {"image/png": base64.b64encode(
        (ROOT / "docs/assets" / image_name).read_bytes()).decode()}}
    cells.append(demo)
    result = nbformat.v4.new_notebook(cells=cells)
    result.metadata.kernelspec = {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"}
    result.metadata["submission"] = {key: metadata[key] for key in ("data_sha256", "model_sha256")}
    nbformat.write(result, ROOT / "notebooks/term_project.ipynb")


if __name__ == "__main__":
    main()
