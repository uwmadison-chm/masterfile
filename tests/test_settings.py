# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from pathlib import Path

import pytest

from masterfile import errors
from masterfile.settings import Settings


def load(tmp_path, text):
    path = tmp_path / "settings.yml"
    path.write_text(text, encoding="utf-8")
    return Settings.from_file(path)


def problem(tmp_path, text):
    with pytest.raises(errors.LoadError) as info:
        load(tmp_path, text)
    (only,) = info.value.problems
    return only


class TestSettings:
    def test_minimal(self, tmp_path):
        s = load(tmp_path, "index_column: id\ncomponents: [a, b]\n")
        assert s.index_column == "id"
        assert s.index_columns == ("id",)
        assert s.components == ("a", "b")
        assert s.ordering_list == [(), ()]

    def test_orderings(self, tmp_path):
        s = load(tmp_path, "index_column: id\ncomponents: [a, b]\norderings:\n  b: [y, x]\n")
        assert s.ordering_list == [(), ("y", "x")]

    def test_missing_file(self, tmp_path):
        with pytest.raises(errors.LoadError) as info:
            Settings.from_file(tmp_path / "settings.yml")
        assert isinstance(info.value.problems[0], errors.FileReadError)

    def test_invalid_yaml_reports_line(self, tmp_path):
        p = problem(tmp_path, "index_column: id\ncomponents: [unclosed\n")
        assert isinstance(p, errors.YAMLError)
        assert p.locations[0].line_number is not None

    def test_empty_file(self, tmp_path):
        p = problem(tmp_path, "")
        assert isinstance(p, errors.SettingsError)

    def test_unknown_key(self, tmp_path):
        p = problem(tmp_path, "index_column: id\ncomponents: [a]\ncomponets: [b]\n")
        assert "componets" in p.message

    @pytest.mark.parametrize(
        "text",
        [
            "components: [a]\n",
            "index_column: id\n",
            "index_column: id\ncomponents: []\n",
            "index_column: id\ncomponents: a\n",
            "index_column: [id]\ncomponents: [a]\n",
            "index_column: id\ncomponents: [a]\norderings: [a]\n",
            "index_column: id\ncomponents: [a]\norderings:\n  zzz: [x]\n",
        ],
    )
    def test_invalid_values(self, tmp_path, text):
        assert isinstance(problem(tmp_path, text), errors.SettingsError)

    def test_toml(self, tmp_path):
        (tmp_path / "settings.toml").write_text(
            'index_column = "id"\ncomponents = ["a", "b"]\n[orderings]\nb = ["y", "x"]\n'
        )
        s = Settings.find(tmp_path)
        assert s.index_column == "id"
        assert s.ordering_list == [(), ("y", "x")]

    def test_json(self, tmp_path):
        (tmp_path / "settings.json").write_text('{"index_column": "id", "components": ["a"]}')
        assert Settings.find(tmp_path).components == ("a",)

    def test_yaml_extension(self, tmp_path):
        (tmp_path / "settings.yaml").write_text("index_column: id\ncomponents: [a]\n")
        assert Settings.find(tmp_path).index_column == "id"

    def test_invalid_toml(self, tmp_path):
        (tmp_path / "settings.toml").write_text('index_column = "id\n')
        with pytest.raises(errors.LoadError) as info:
            Settings.find(tmp_path)
        assert isinstance(info.value.problems[0], errors.TOMLError)

    def test_invalid_json_reports_line(self, tmp_path):
        # Missing comma; reported on line 3 on every Python version.
        (tmp_path / "settings.json").write_text('{\n"index_column": "id"\n"components": ["a"]}')
        with pytest.raises(errors.LoadError) as info:
            Settings.find(tmp_path)
        (p,) = info.value.problems
        assert isinstance(p, errors.JSONError)
        assert p.locations[0].line_number == 3

    def test_unknown_key_in_toml(self, tmp_path):
        (tmp_path / "settings.toml").write_text('index_column = "id"\ncomponents = ["a"]\nx = 1\n')
        with pytest.raises(errors.LoadError):
            Settings.find(tmp_path)

    def test_none_found(self, tmp_path):
        with pytest.raises(errors.LoadError) as info:
            Settings.find(tmp_path)
        assert "no settings file found" in info.value.problems[0].message

    def test_more_than_one(self, tmp_path):
        (tmp_path / "settings.yml").write_text("index_column: id\ncomponents: [a]\n")
        (tmp_path / "settings.json").write_text('{"index_column": "id", "components": ["a"]}')
        with pytest.raises(errors.LoadError) as info:
            Settings.find(tmp_path)
        (p,) = info.value.problems
        assert len(p.locations) == 2


def test_find_root_walks_up_to_the_settings_file(tmp_path: Path, monkeypatch) -> None:
    from masterfile.settings import find_root

    (tmp_path / "settings.toml").write_text('index_column = "id"\ncomponents = ["a"]\n')
    deep = tmp_path / "x" / "y"
    deep.mkdir(parents=True)
    assert find_root(deep) == tmp_path
    monkeypatch.chdir(deep)
    assert find_root() == Path("../..")
    monkeypatch.chdir(tmp_path)
    assert find_root() == Path(".")


def test_find_root_outside_a_masterfile(tmp_path: Path) -> None:
    from masterfile.settings import find_root

    with pytest.raises(errors.LoadError, match="not inside a masterfile"):
        find_root(tmp_path)
