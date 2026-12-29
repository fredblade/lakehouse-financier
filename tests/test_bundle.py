"""The Databricks job must only call commands and options the package really has."""

from pathlib import Path

import pytest
import yaml

from nordet.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
JOB = yaml.safe_load((ROOT / "resources" / "nordet_job.yml").read_text("utf-8"))
TASKS = JOB["resources"]["jobs"]["nordet_medallion"]["tasks"]


@pytest.mark.parametrize("task", TASKS, ids=[t["task_key"] for t in TASKS])
def test_task_parameters_are_accepted_by_the_cli(task):
    args = build_parser().parse_args(
        [p.replace("{{job.parameters.batch}}", "all") for p in task["python_wheel_task"]["parameters"]]
    )
    assert args.command == task["task_key"]


def test_tasks_form_a_chain():
    keys = [task["task_key"] for task in TASKS]
    for previous, task in zip(keys, TASKS[1:], strict=False):
        assert task["depends_on"] == [{"task_key": previous}]


def test_entry_point_is_declared_by_the_package():
    project = (ROOT / "pyproject.toml").read_text("utf-8")
    assert 'nordet = "nordet.cli:main"' in project


@pytest.mark.parametrize("notebook", sorted((ROOT / "notebooks" / "databricks").glob("*.py")))
def test_notebooks_are_valid_python(notebook):
    compile(notebook.read_text("utf-8"), str(notebook), "exec")
