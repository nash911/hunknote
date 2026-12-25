"""Tests for reading the package version."""

import tomllib
from importlib.metadata import PackageNotFoundError
from pathlib import Path

from hunknote.cli import main


def test_version_falls_back_to_pyproject(mocker):
    mocker.patch.object(main, "version", side_effect=PackageNotFoundError)
    pyproject = Path(__file__).parent.parent / "pyproject.toml"
    expected = tomllib.loads(pyproject.read_text())["project"]["version"]
    assert main.get_version() == expected
