"""
End-to-end tests of the `masterfile` command.

These run the installed console script in a subprocess and compare its output
with files in tests/golden/. The joined CSV is the interface people depend on,
so any change to it should show up as a diff to a golden file in review.

To regenerate the golden files after an intentional output change:

    MASTERFILE_UPDATE_GOLDEN=1 uv run pytest tests/test_cli_golden.py
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
EXAMPLES = TESTS / "examples"
GOLDEN = TESTS / "golden"
UPDATE = os.environ.get("MASTERFILE_UPDATE_GOLDEN") == "1"


def masterfile_exe() -> str:
    bindir = Path(sys.executable).parent
    for name in ("masterfile", "masterfile.exe"):
        candidate = bindir / name
        if candidate.exists():
            return str(candidate)
    found = shutil.which("masterfile")
    if found is None:
        pytest.fail("masterfile console script is not installed")
    return found


def run(*args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    # Relative paths keep absolute checkout locations out of the output.
    return subprocess.run(
        [masterfile_exe(), *args],
        cwd=EXAMPLES,
        input=stdin,
        capture_output=True,
        check=False,
    )


def assert_golden(actual: bytes, name: str) -> None:
    golden = GOLDEN / name
    if UPDATE:
        golden.write_bytes(actual)
    assert golden.exists(), f"missing golden file {golden}; set MASTERFILE_UPDATE_GOLDEN=1"
    assert actual == golden.read_bytes()


@pytest.mark.parametrize("fixture", ["good", "join_edge"])
def test_join_to_stdout(fixture: str) -> None:
    result = run("join", fixture, "-")
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, f"{fixture}.join.csv")


@pytest.mark.parametrize("fixture", ["good", "join_edge"])
def test_join_to_file_matches_stdout(fixture: str, tmp_path: Path) -> None:
    out = tmp_path / "joined.csv"
    result = run("join", fixture, str(out))
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == (GOLDEN / f"{fixture}.join.csv").read_bytes()


@pytest.mark.xfail(strict=True, reason="join must refuse duplicate IDs and columns (#36)")
def test_join_refuses_duplicates(tmp_path: Path) -> None:
    out = tmp_path / "joined.csv"
    result = run("join", "duplicates", str(out))
    assert result.returncode != 0
    assert not out.exists()


def test_extract() -> None:
    result = run(
        "extract", "--skip", "1", "--index_column", "id_number", "good", "foo_input.csv", "-"
    )
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "good.extract.csv")


def test_pretty() -> None:
    result = run("pretty", "good", "-")
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "good.pretty.csv")


def test_create() -> None:
    # Row order comes from set iteration and isn't stable (#20), so compare sorted lines.
    result = run("create", "good", "-")
    assert result.returncode == 0, result.stderr
    lines = sorted(result.stdout.splitlines(keepends=True))
    assert_golden(b"".join(lines), "good.create.sorted.csv")


def test_dos() -> None:
    result = run("dos", stdin=(EXAMPLES / "dos_input.txt").read_bytes())
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "dos_output.txt")


def test_validate_clean() -> None:
    result = run("validate", "good")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == b"No problems found!"


def test_validate_problems() -> None:
    result = run("validate", "problems")
    assert result.returncode == 1
    assert_golden(result.stdout, "problems.validate.txt")


def test_validate_missing_settings() -> None:
    result = run("validate", "good/dictionary")
    assert result.returncode == 1
    assert b"can't read settings file" in result.stdout


@pytest.mark.parametrize("command", ["join", "create", "pretty"])
def test_missing_settings_is_an_error_not_a_traceback(command: str) -> None:
    result = run(command, "good/dictionary", "-")
    assert result.returncode == 1
    assert b"can't read settings file" in result.stderr
    assert b"Traceback" not in result.stderr


def test_join_with_no_data_files_writes_header(tmp_path: Path) -> None:
    (tmp_path / "settings.yml").write_text("index_column: ppt_id\ncomponents: [a, b]\n")
    result = run("join", str(tmp_path), "-")
    assert result.returncode == 0, result.stderr
    assert result.stdout == b"ppt_id\r\n"


def test_no_subcommand_prints_help() -> None:
    result = run()
    assert result.returncode == 0
    assert b"usage: masterfile" in result.stdout
