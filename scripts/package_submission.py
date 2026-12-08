"""Create a delivery ZIP from an explicit list of project files/directories."""

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from scripts.refresh_experiments import data_digest, fingerprint
    metadata = json.loads((ROOT / "reports/experiment_metadata.json").read_text())
    if metadata["model_sha256"] != fingerprint():
        raise ValueError("The model changed: refresh the experimental results first.")
    if metadata["data_sha256"] != data_digest(ROOT / "reports/experiment_rows.csv"):
        raise ValueError("The scenario cache does not match its provenance.")
    nb = json.loads((ROOT / "notebooks/term_project.ipynb").read_text(encoding="utf-8"))
    if not nb["metadata"].get("execution_validation", {}).get("isolated_without_project_package"):
        raise ValueError("Execute the self-contained final notebook before packaging.")
    if any(nb["metadata"]["submission"][key] != metadata[key]
           for key in ("model_sha256", "data_sha256")):
        raise ValueError("Rebuild the final notebook after changing the model or scenario data.")
    output = ROOT / "output/submission"
    output.mkdir(parents=True, exist_ok=True)
    path = output / "seng331_p14_submission.zip"
    files = [ROOT / name for name in ("README.md", "pyproject.toml", "uv.lock", ".gitignore")]
    for directory in ("src", "visualization", "notebooks", "docs", "tests", "reports", "scripts"):
        files.extend(p for p in (ROOT / directory).rglob("*") if p.is_file()
                     and not {"__pycache__", ".ipynb_checkpoints"}.intersection(p.parts)
                     and not any(part.endswith(".egg-info") for part in p.relative_to(ROOT).parts)
                     and p.suffix != ".pyc")
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(set(files)):
            archive.write(file, "SENG331-P14/" + file.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP validation failed.")
        if any(".venv" in n.split("/") or ".git" in n.split("/") for n in archive.namelist()):
            raise ValueError("Unexpected environment/history files in delivery ZIP.")
        print(f"Created {path}\n{len(archive.namelist())} files, {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
