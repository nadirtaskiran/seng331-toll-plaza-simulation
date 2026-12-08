"""Execute notebook cells in fresh IPython processes and save rich outputs.

This uses the same IPython cell evaluator as a notebook, with the inline plotting
backend, without starting a browser or a Jupyter server. Exceptions abort the run.
The final notebook is additionally checked without the local tollplaza package.
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def execute(path, isolated=False):
    import nbformat
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    os.environ["MPLBACKEND"] = "module://matplotlib_inline.backend_inline"
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT.parent / "tmp/animation-mpl"))
    sandbox = None
    original_cwd = Path.cwd()
    if isolated:
        isolation_root = (ROOT.parent / "tmp").resolve()
        isolation_root.mkdir(exist_ok=True)
        sandbox = tempfile.TemporaryDirectory(prefix="seng331-notebook-", dir=isolation_root)
        os.chdir(sandbox.name)
        class NoLocalPackage:
            def find_spec(self, fullname, path=None, target=None):
                if fullname == "tollplaza" or fullname.startswith("tollplaza."):
                    raise ModuleNotFoundError("The portable notebook must use its inline model.")
                return None
        sys.meta_path.insert(0, NoLocalPackage())
    else:
        os.chdir(path.parent)
    nb = nbformat.read(path, as_version=4)
    nbformat.validate(nb)
    shell = InteractiveShell.instance()
    from matplotlib_inline.backend_inline import configure_inline_support, set_matplotlib_formats
    configure_inline_support(shell, "module://matplotlib_inline.backend_inline")
    set_matplotlib_formats("png")
    executed = images = 0
    try:
        for index, cell in enumerate(nb.cells):
            if cell.cell_type != "code":
                continue
            cell.outputs = []
            with capture_output(display=True) as output:
                result = shell.run_cell(cell.source, store_history=True)
            error = result.error_before_exec or result.error_in_exec
            if error:
                print(output.stdout, flush=True)
                print(output.stderr, flush=True)
                raise RuntimeError(f"{path.name}, cell {index}: {error}") from error
            if output.stdout:
                cell.outputs.append(nbformat.v4.new_output("stream", name="stdout", text=output.stdout))
            if output.stderr:
                cell.outputs.append(nbformat.v4.new_output("stream", name="stderr", text=output.stderr))
            for rich in output.outputs:
                cell.outputs.append(nbformat.v4.new_output("display_data", data=rich.data, metadata=rich.metadata))
                images += "image/png" in rich.data
            executed += 1
            cell.execution_count = executed
            if executed % 5 == 0:
                print(f"{path.name}: {executed} cells complete", flush=True)
        nb.metadata["execution_validation"] = {
            "method": "fresh IPython process, inline Matplotlib, sequential code cells",
            "code_cells": executed, "plot_outputs": images,
            "isolated_without_project_package": isolated,
        }
        nbformat.validate(nb)
        nbformat.write(nb, path)
        print(f"PASS {path.name}: {executed} cells, {images} plot outputs; isolated={isolated}", flush=True)
    finally:
        shell.reset(new_session=False)
        os.chdir(original_cwd)
        if sandbox is not None:
            if Path(sandbox.name).resolve().parent != isolation_root:
                raise RuntimeError("Refusing cleanup outside the notebook isolation directory.")
            sandbox.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--one", type=Path)
    parser.add_argument("--isolated", action="store_true")
    args = parser.parse_args()
    if args.one:
        execute(args.one.resolve(), args.isolated)
        return
    for name in ("basic_simulation.ipynb", "experiments.ipynb", "term_project.ipynb"):
        command = [sys.executable, str(Path(__file__).resolve()), "--one", str(ROOT / "notebooks" / name)]
        if name == "term_project.ipynb":
            command.append("--isolated")
        subprocess.run(command, check=True, timeout=600)


if __name__ == "__main__":
    main()
