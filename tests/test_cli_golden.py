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


def run(
    *args: str, stdin: bytes | None = None, cwd: Path = EXAMPLES
) -> subprocess.CompletedProcess[bytes]:
    # Relative paths keep absolute checkout locations out of the output.
    return subprocess.run(
        [masterfile_exe(), *args],
        cwd=cwd,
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
    result = run("-C", fixture, "join")
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, f"{fixture}.join.csv")


@pytest.mark.parametrize("fixture", ["good", "join_edge"])
def test_join_to_file_matches_stdout(fixture: str, tmp_path: Path) -> None:
    out = tmp_path / "joined.csv"
    result = run("-C", fixture, "join", str(out))
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == (GOLDEN / f"{fixture}.join.csv").read_bytes()


@pytest.mark.parametrize("command", ["join", "create", "pretty"])
def test_duplicates_are_refused(command: str, tmp_path: Path) -> None:
    out = tmp_path / "out.csv"
    result = run("-C", "duplicates", command, str(out))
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
    result = run("-C", str(tmp_path), "join")
    assert result.returncode == 1
    assert result.stdout == b""
    assert message in result.stderr


def test_extract() -> None:
    result = run(
        "-C", "good", "extract", "--skip", "1", "--index_column", "id_number",
        "../foo_input.csv", "-o", "-",
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "good.extract.csv")


EXTRACT_FLAGS = ("-s", "1", "--index-column", "id_number")


def scored_inputs(tmp_path: Path, *stems: str) -> list[str]:
    source = (EXAMPLES / "foo_input.csv").read_bytes()
    paths = []
    for stem in stems:
        path = tmp_path / f"{stem}.csv"
        path.write_bytes(source)
        paths.append(str(path))
    return paths


def test_extract_many_with_rename(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    inputs = scored_inputs(tmp_path, "a_scored", "b_scored")
    result = run(
        "-C", "good", "extract", *inputs, "--out-dir", str(out), "--rename", "_scored$", "",
        *EXTRACT_FLAGS,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in out.iterdir()) == ["a.csv", "b.csv"]
    golden = (GOLDEN / "good.extract.csv").read_bytes()
    assert (out / "a.csv").read_bytes() == golden
    assert (out / "b.csv").read_bytes() == golden


def test_extract_many_keeps_names_and_chains_renames(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    inputs = scored_inputs(tmp_path, "2024-01-31_scored")
    result = run(
        "-C", "good", "extract", *inputs, "-o", str(out),
        "--rename", "_scored$", "", "--rename", r"(\d{4})-(\d{2})-(\d{2})", r"\2_\3_\1",
        *EXTRACT_FLAGS,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert [p.name for p in out.iterdir()] == ["01_31_2024.csv"]

    plain = tmp_path / "plain"
    plain.mkdir()
    result = run("-C", "good", "extract", *inputs, "-o", str(plain), *EXTRACT_FLAGS)
    assert result.returncode == 0, result.stderr
    assert [p.name for p in plain.iterdir()] == ["2024-01-31_scored.csv"]


@pytest.mark.parametrize(
    ("stems", "rename", "message"),
    [
        (["a_scored", "a"], ["--rename", "_scored$", ""], b"would all be written to a.csv"),
        (["a_scored"], ["--rename", "(", ""], b"invalid --rename pattern"),
        (["a_scored"], ["--rename", ".*", ""], b"into ''"),
        (["a_scored"], ["--rename", "_scored", r"\9"], b"invalid --rename replacement"),
    ],
)
def test_extract_many_refuses_bad_names(
    tmp_path: Path, stems: list[str], rename: list[str], message: bytes
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    inputs = scored_inputs(tmp_path, *stems)
    result = run("-C", "good", "extract", *inputs, "-o", str(out), *rename, *EXTRACT_FLAGS)
    assert result.returncode == 1
    assert message in result.stderr
    assert list(out.iterdir()) == []


def test_extract_many_refuses_overwriting_inputs(tmp_path: Path) -> None:
    inputs = scored_inputs(tmp_path, "a")
    before = Path(inputs[0]).read_bytes()
    result = run("-C", "good", "extract", *inputs, "-o", str(tmp_path), *EXTRACT_FLAGS)
    assert result.returncode == 1
    assert b"would overwrite an input file" in result.stderr
    assert Path(inputs[0]).read_bytes() == before


def test_extract_many_writes_nothing_if_any_input_fails(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    inputs = scored_inputs(tmp_path, "a")
    bad = tmp_path / "b.csv"
    bad.write_text("other_id,x\n1,2\n")
    result = run("-C", "good", "extract", *inputs, str(bad), "-o", str(out), *EXTRACT_FLAGS)
    assert result.returncode == 1
    assert list(out.iterdir()) == []


def test_extract_many_needs_existing_out_dir(tmp_path: Path) -> None:
    inputs = scored_inputs(tmp_path, "a")
    result = run("-C", "good", "extract", *inputs, "-o", str(tmp_path / "nope"), *EXTRACT_FLAGS)
    assert result.returncode == 1
    assert b"doesn't exist" in result.stderr


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["foo_input.csv", "bar.csv", "-o", "-"], b"stdout takes exactly one input file"),
        (["foo_input.csv", "-o", "-", "--rename", "x", "y"], b"stdout takes exactly one"),
    ],
)
def test_extract_stdout_usage_errors(args: list[str], message: bytes) -> None:
    result = run("-C", "good", "extract", *args, *EXTRACT_FLAGS)
    assert result.returncode == 1
    assert message in result.stderr
    assert result.stdout == b""


def test_pretty() -> None:
    result = run("-C", "good", "pretty")
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "good.pretty.csv")


def test_create() -> None:
    result = run("-C", "good", "create")
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "good.create.csv")


def test_create_output_loads_as_a_dictionary(tmp_path: Path) -> None:
    mf = tmp_path / "mf"
    shutil.copytree(EXAMPLES / "good", mf, ignore=shutil.ignore_patterns("dictionary"))
    (mf / "dictionary").mkdir()
    result = run("-C", str(mf), "create", "dictionary/blank.csv")
    assert result.returncode == 0, result.stderr
    result = run("-C", str(mf), "validate")
    assert result.returncode == 0, result.stdout + result.stderr


def test_create_skips_misformatted_columns(tmp_path: Path) -> None:
    (tmp_path / "settings.yml").write_text("index_column: id\ncomponents: [a, b]\n")
    (tmp_path / "d.csv").write_text("id,x_1,short,x_2_extra\n1,2,3,4\n")
    result = run("-C", str(tmp_path), "create")
    assert result.returncode == 0, result.stderr
    assert result.stdout == b"component,short_name\r\na,x\r\nb,1\r\n"
    assert b"skipping short" in result.stderr
    assert b"skipping x_2_extra" in result.stderr


def test_non_ascii_round_trips_as_utf8(tmp_path: Path) -> None:
    mf = tmp_path / "mf"
    (mf / "dictionary").mkdir(parents=True)
    (mf / "settings.yml").write_text("index_column: id\ncomponents: [m, v]\n")
    (mf / "d.csv").write_text("id,sr_café\nñ1,日本\n", encoding="utf-8")
    (mf / "dictionary" / "dict.csv").write_text(
        "component,short_name,label\nm,sr,Größe\nv,café,naïve\n", encoding="utf-8"
    )
    joined = run("-C", str(mf), "join")
    assert joined.returncode == 0, joined.stderr
    assert joined.stdout == "id,sr_café\r\nñ1,日本\r\n".encode()
    pretty = run("-C", str(mf), "pretty")
    assert pretty.returncode == 0, pretty.stderr
    assert "Größe".encode() in pretty.stdout
    assert "naïve".encode() in pretty.stdout
    created = run("-C", str(mf), "create")
    assert created.returncode == 0, created.stderr
    assert "v,café\r\n".encode() in created.stdout
    extracted = run("-C", str(mf), "extract", "d.csv", "-o", "-")
    assert extracted.returncode == 0, extracted.stderr
    assert extracted.stdout == joined.stdout


@pytest.mark.parametrize("command", ["join", "create", "pretty", "extract"])
def test_csv_output_is_crlf(command: str) -> None:
    args = ["../foo_input.csv", "-o", "-", *EXTRACT_FLAGS] if command == "extract" else []
    result = run(command, *args, cwd=EXAMPLES / "good")
    assert result.returncode == 0, result.stderr
    assert result.stdout.count(b"\n") == result.stdout.count(b"\r\n") > 0


def test_dos() -> None:
    result = run("dos", stdin=(EXAMPLES / "dos_input.txt").read_bytes())
    assert result.returncode == 0, result.stderr
    assert_golden(result.stdout, "dos_output.txt")


def test_validate_clean() -> None:
    result = run("-C", "good", "validate")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == b"No problems found!"


def test_validate_problems() -> None:
    result = run("-C", "problems", "validate")
    assert result.returncode == 1
    assert_golden(result.stdout, "problems.validate.txt")


@pytest.mark.parametrize("command", ["join", "create", "pretty", "validate"])
def test_outside_a_masterfile_is_an_error_not_a_traceback(command: str, tmp_path: Path) -> None:
    result = run(command, cwd=tmp_path)
    assert result.returncode == 1
    assert b"not inside a masterfile" in result.stdout + result.stderr
    assert b"Traceback" not in result.stderr


@pytest.mark.parametrize("subdir", ["dictionary", "."])
def test_finds_masterfile_from_a_subdirectory(subdir: str) -> None:
    result = run("join", cwd=EXAMPLES / "good" / subdir)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


def test_dash_c_from_a_subdirectory() -> None:
    result = run("-C", "good/dictionary", "join")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


def test_dash_c_missing_directory() -> None:
    result = run("-C", "nope", "join")
    assert result.returncode == 1
    assert b"can't change to nope" in result.stderr


def test_extract_defaults_to_the_masterfile_directory(tmp_path: Path) -> None:
    mf = tmp_path / "mf"
    shutil.copytree(EXAMPLES / "good", mf)
    inputs = scored_inputs(tmp_path, "baz_scored")
    result = run(
        "extract", *inputs, "--rename", "_scored$", "", *EXTRACT_FLAGS, cwd=mf / "dictionary"
    )
    assert result.returncode == 0, result.stderr
    assert (mf / "baz.csv").read_bytes() == (GOLDEN / "good.extract.csv").read_bytes()


def test_join_with_no_data_files_writes_header(tmp_path: Path) -> None:
    (tmp_path / "settings.yml").write_text("index_column: ppt_id\ncomponents: [a, b]\n")
    result = run("-C", str(tmp_path), "join")
    assert result.returncode == 0, result.stderr
    assert result.stdout == b"ppt_id\r\n"


def test_no_subcommand_prints_help() -> None:
    result = run()
    assert result.returncode == 0
    assert b"usage: masterfile" in result.stdout.lower()
    for command in (b"create", b"pretty", b"join", b"extract", b"validate", b"dos"):
        assert command in result.stdout


def test_verbose_after_command_is_not_a_file_name() -> None:
    result = run("join", "-v", cwd=EXAMPLES / "good")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()
    assert not (EXAMPLES / "good" / "-v").exists()


def test_verbose_before_command() -> None:
    result = run("-v", "-C", "good", "join")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


@pytest.mark.parametrize(
    "args",
    [
        ["extract", "--skip", "1", "--index-column", "id_number", "../foo_input.csv", "-o", "-"],
        ["extract", "-s", "1", "--index_column=id_number", "../foo_input.csv", "--out-dir=-"],
        ["extract", "--skip=1", "--index_column", "id_number", "-o", "-", "../foo_input.csv"],
    ],
)
def test_extract_flag_spellings(args: list[str]) -> None:
    result = run(*args, cwd=EXAMPLES / "good")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.extract.csv").read_bytes()


def test_pretty_condense_flags() -> None:
    condensed = run("-C", "good", "pretty", "--condense")
    full = run("-C", "good", "pretty", "--no-condense")
    assert condensed.returncode == full.returncode == 0
    assert condensed.stdout == (GOLDEN / "good.pretty.csv").read_bytes()
    assert len(full.stdout) > len(condensed.stdout)


def test_version() -> None:
    result = run("--version")
    assert result.returncode == 0
    assert result.stdout.strip() == masterfile.__version__.encode()


def test_python_dash_m() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "masterfile", "join"],
        cwd=EXAMPLES / "good",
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
    result = run("-C", str(tmp_path), "join")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (GOLDEN / "good.join.csv").read_bytes()


def test_more_than_one_settings_file_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "settings.yml").write_text("index_column: ppt_id\ncomponents: [a, b]\n")
    (tmp_path / "settings.toml").write_text('index_column = "ppt_id"\ncomponents = ["a", "b"]\n')
    result = run("-C", str(tmp_path), "join")
    assert result.returncode == 1
    assert b"more than one settings file" in result.stderr
