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
    # File discovery order comes from glob() and varies by filesystem, so
    # compare the set of messages rather than their order.
    messages = {line for line in result.stdout.decode().splitlines() if not line.startswith(" ")}
    # Locations aren't checked here: several are currently wrong (#38).
    assert messages == {
        "blank index value",
        "column bad_id has 2 components",
        "column sr_t1_five_components_bad has 5 components",
        "column sr_t1_threeComponent has 3 components",
        "duplicate column dup_t1_one_file",
        "duplicate column dup_t1_two_files",
        "duplicate index value 1003",
        "index column ppt_id not found",
        "measure one not found in dictionary",
        "measure two not found in dictionary",
        "modality dup not found in dictionary",
        "unable to find dictionary index ['component', 'short_name']",
        "variable file not found in dictionary",
        "variable files not found in dictionary",
    }


def test_no_subcommand_prints_help() -> None:
    result = run()
    assert result.returncode == 0
    assert b"usage: masterfile" in result.stdout
