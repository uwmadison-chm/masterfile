# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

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
