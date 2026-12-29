# One-command local run (Docker Desktop required).
#   .\run.ps1            full pipeline: data -> lakehouse -> warehouse -> forecast -> reports
#   .\run.ps1 test       pytest
#   .\run.ps1 lint       ruff and sqlfluff
#   .\run.ps1 notebook   re-execute the exploration notebook
param([ValidateSet("all", "test", "lint", "notebook")][string]$Task = "all")

Set-Location $PSScriptRoot
docker compose build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

switch ($Task) {
    "all" { docker compose run --rm pipeline }
    "test" { docker compose run --rm pipeline python -m pytest -q }
    "lint" { docker compose run --rm pipeline sh scripts/lint.sh }
    "notebook" { docker compose run --rm pipeline python scripts/run_notebook.py }
}
exit $LASTEXITCODE
