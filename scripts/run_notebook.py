"""Execute the exploration notebook in place, so the committed outputs come from a real run."""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "analyse" / "exploration.ipynb"

notebook = nbformat.read(NOTEBOOK, as_version=4)
NotebookClient(notebook, timeout=600, resources={"metadata": {"path": str(NOTEBOOK.parent)}}).execute()
for cell in notebook.cells:
    cell.metadata.pop("execution", None)
nbformat.write(notebook, NOTEBOOK)
print(f"Executed {NOTEBOOK}")
