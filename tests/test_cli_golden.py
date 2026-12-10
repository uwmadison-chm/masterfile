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

import masterfile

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


@pytest.mark.parametrize("command", ["join", "create", "pretty"])
def test_duplicates_are_refused(command: str, tmp_path: Path) -> None:
    out = tmp_path / "out.csv"
    result = run(command, "duplicates", str(out))
    assert result.returncode == 1
    assert not out.exists()
    assert result.stdout == b""
    assert_golden(result.stderr, "duplicates.refused.txt")


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"f.csv": "ppt_id,a_1\n1,x\n,y\n,z\n"}, b"blank index value"),
        (
            {"f.csv": "ppt_id,a_1\n1,x\n", "g.csv": "id,a_2\n1,y\n"},
            b"index column ppt_id not found",
        ),
        ({"f.csv": "ppt_id,a_1\n1,x\n", "g.csv": b"\xff\xfe\x00"}, b"can't read"),
        ({"f.csv": "ppt_id,a_1,a_1\n1,x,y\n"}, b"duplicate column a_1"),
    ],
)
def test_join_refuses_unsafe_data(
    files: dict[str, str | bytes], message: bytes, tmp_path: Path
) -> None:
    (tmp_path / "settings.yml").write_text("index_column: ppt_id\ncomponents: [a, b]\n")
    for name, content in files.items():
        if isinstance(content, bytes):
            (tmp_path / name).write_bytes(content)
        else:
            (tmp_path / name).write_text(content)
    result = run("join", str(tmp_path), "-")
    assert result.returncode == 1
    assert result.stdout == b""
    assert message in result.stderr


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
    assert b"no settings file found" in result.stdout


@pytest.mark.parametrize("command", ["join", "create", "pretty"])
def test_missing_settings_is_an_error_not_a_traceback(command: str) -> None:
    result = run(command, "good/dictionary", "-")
    assert result.returncode == 1
    assert b"no settings file found" in result.stderr
    assert b"Traceback" not in result.stderr


def test_join_with_no_data_files_writes_header(tmp_path: Path) -> None:
    (tmp_path / "settings.yml").write_text("index_column: ppt_id\ncomponents: [a, b]\n")
    result = run("join", str(tmp_path), "-")
    assert result.returncode == 0, result.stderr
    assert result.stdout == b"ppt_id\r\n"


def test_no_subcommand_prints_help() -> None:
    result = run()
    assert result.returncode == 0
    assert b"usage: masterfile" in result.stdout.lower()
    for command in (b"create", b"pretty", b"join", b"extract", b"validate", b"dos"):
        assert command in result.stdout


def test_verbose_before_command() -> None:
    result = run("-v", "join", "good", "-")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


@pytest.mark.parametrize(
    "args",
    [
        ["extract", "--skip", "1", "--index-column", "id_number", "good", "foo_input.csv", "-"],
        ["extract", "-s", "1", "--index_column=id_number", "good", "foo_input.csv", "-"],
        ["extract", "--skip=1", "--index_column", "id_number", "good", "foo_input.csv", "-"],
    ],
)
def test_extract_flag_spellings(args: list[str]) -> None:
    result = run(*args)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.extract.csv").read_bytes()


def test_pretty_condense_flags() -> None:
    condensed = run("pretty", "--condense", "good", "-")
    full = run("pretty", "--no-condense", "good", "-")
    assert condensed.returncode == full.returncode == 0
    assert condensed.stdout == (GOLDEN / "good.pretty.csv").read_bytes()
    assert len(full.stdout) > len(condensed.stdout)


def test_version() -> None:
    result = run("--version")
    assert result.returncode == 0
    assert result.stdout.strip() == masterfile.__version__.encode()


def test_python_dash_m() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "masterfile", "join", "good", "-"],
        cwd=EXAMPLES,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


def test_unknown_command_fails() -> None:
    result = run("frobnicate")
    assert result.returncode != 0


@pytest.mark.parametrize(
    ("name", "text"),
    [
        (
            "settings.toml",
            'index_column = "ppt_id"\n'
            'components = ["modality", "timepoint", "measure", "variable"]\n'
            "[orderings]\n"
            'variable = ["var2", "sum", "var1"]\n'
            'timepoint = ["t1", "post"]\n',
        ),
        (
            "settings.json",
            '{"index_column": "ppt_id",'
            ' "components": ["modality", "timepoint", "measure", "variable"],'
            ' "orderings": {"variable": ["var2", "sum", "var1"], "timepoint": ["t1", "post"]}}',
        ),
    ],
)
def test_join_with_other_settings_formats(name: str, text: str, tmp_path: Path) -> None:
    for csv in (EXAMPLES / "good").glob("*.csv"):
        shutil.copy(csv, tmp_path)
    (tmp_path / name).write_text(text)
    result = run("join", str(tmp_path), "-")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


def test_more_than_one_settings_file_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "settings.yml").write_text("index_column: ppt_id\ncomponents: [a, b]\n")
    (tmp_path / "settings.toml").write_text('index_column = "ppt_id"\ncomponents = ["a", "b"]\n')
    result = run("join", str(tmp_path), "-")
    assert result.returncode == 1
    assert b"more than one settings file" in result.stderr
