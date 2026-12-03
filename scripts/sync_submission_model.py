"""Refresh the submission notebook's executable model and graph attachment."""

import argparse
import base64
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "experiments.ipynb"
MODEL_FILES = ("vehicle.py", "booth.py", "plaza.py", "simulator.py")


def model_source():
    blocks = []
    for filename in MODEL_FILES:
        path = ROOT / "src" / "tollplaza" / filename
        source = path.read_text(encoding="utf-8").split('\nif __name__ == "__main__":', 1)[0]
        # The definitions share a notebook namespace, replacing relative imports.
        lines = [line for line in source.splitlines() if not line.startswith("from .")]
        blocks.append(f"# From src/tollplaza/{filename}\n" + "\n".join(lines).rstrip())
    return "\n\n\n".join(blocks).splitlines(keepends=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the notebook needs refreshing.")
    args = parser.parse_args()

    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = {cell["id"]: cell for cell in notebook["cells"]}
    model = cells["model-source"]
    graph = cells["event-graph"]
    svg = (ROOT / "docs" / "assets" / "event_graph.svg").read_text(encoding="utf-8")
    attachment = {"event_graph.svg": {"image/svg+xml": [base64.b64encode(svg.encode()).decode()]}}
    source = model_source()
    if model["source"] == source and graph["attachments"] == attachment:
        return
    if args.check:
        parser.exit(1, "Submission notebook model or event graph needs refreshing.\n")

    model.update(source=source, outputs=[], execution_count=None)
    graph["attachments"] = attachment
    NOTEBOOK.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")


if __name__ == "__main__":
    main()
