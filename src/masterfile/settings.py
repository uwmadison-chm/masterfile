"""
Masterfile settings, read from a settings file in the masterfile directory.

The file can be YAML (settings.yml or settings.yaml), TOML (settings.toml),
or JSON (settings.json), with the same keys in each. Exactly one must exist.
"""

from __future__ import annotations

import json
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .errors import (
    FileReadError,
    JSONError,
    LoadError,
    Location,
    SettingsError,
    TOMLError,
    YAMLError,
)

SETTINGS_FILENAMES = ("settings.yml", "settings.yaml", "settings.toml", "settings.json")

KNOWN_KEYS = ("index_column", "components", "orderings")


def find_root(start: str | Path = ".") -> Path:
    """
    The masterfile directory containing start: the nearest of start and its
    parents that has a settings file, the way git finds a repository. The
    result is relative to the current directory when start is, so paths in
    error messages stay short. Raises LoadError if there is none.
    """
    start_path = Path(start)
    here = start_path.resolve()
    for candidate in (here, *here.parents):
        if any((candidate / name).is_file() for name in SETTINGS_FILENAMES):
            if start_path.is_absolute():
                return candidate
            return Path(os.path.relpath(candidate))
    raise LoadError(
        [
            FileReadError(
                locations=[Location(str(here))],
                message="not inside a masterfile (no "
                + ", ".join(SETTINGS_FILENAMES)
                + " here or in any parent directory); cd into one or use -C DIR",
            )
        ]
    )


@dataclass(frozen=True)
class Settings:
    # The columns that identify a row. Only single-column keys are supported
    # for now; long-format data with composite keys is #44.
    index_columns: tuple[str, ...]

    # The parts of a data column name, in order: e.g. modality, timepoint,
    # measure, variable for sr_t1_panas_pa.
    components: tuple[str, ...]

    # Preferred order of values for each component, used to sort columns.
    orderings: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def index_column(self) -> str:
        (column,) = self.index_columns
        return column

    @property
    def ordering_list(self) -> list[tuple[str, ...]]:
        return [self.orderings.get(component, ()) for component in self.components]

    @classmethod
    def from_dict(cls, data: Any, filename: str = "settings") -> Settings:
        """Build Settings from parsed YAML, raising LoadError on any problem."""

        def fail(message: str) -> LoadError:
            return LoadError([SettingsError(locations=[Location(filename)], message=message)])

        if not isinstance(data, dict):
            raise fail("settings must be a mapping with index_column and components")

        unknown = sorted(set(data) - set(KNOWN_KEYS))
        if unknown:
            raise fail(f"unknown setting(s) {', '.join(unknown)}; valid: {', '.join(KNOWN_KEYS)}")

        index_column = data.get("index_column")
        if not isinstance(index_column, str) or not index_column.strip():
            raise fail("index_column is required and must be a column name")

        components = data.get("components")
        if (
            not isinstance(components, list)
            or not components
            or not all(isinstance(c, str) and c for c in components)
        ):
            raise fail("components is required and must be a non-empty list of names")

        raw_orderings = data.get("orderings") or {}
        if not isinstance(raw_orderings, dict):
            raise fail("orderings must map component names to lists of values")
        orderings: dict[str, tuple[str, ...]] = {}
        for component, values in raw_orderings.items():
            if component not in components:
                raise fail(f"orderings refers to unknown component {component}")
            if not isinstance(values, list):
                raise fail(f"orderings for {component} must be a list")
            orderings[component] = tuple(str(v) for v in values)

        return cls(
            index_columns=(index_column,),
            components=tuple(components),
            orderings=orderings,
        )

    @classmethod
    def find(cls, directory: str | Path) -> Settings:
        """
        Load the one settings file in directory. Raises LoadError if there
        are none or more than one.
        """
        root = Path(directory)
        found = [root / name for name in SETTINGS_FILENAMES if (root / name).is_file()]
        if not found:
            raise LoadError(
                [
                    FileReadError(
                        locations=[Location(str(root))],
                        message="no settings file found (looked for "
                        + ", ".join(SETTINGS_FILENAMES)
                        + ")",
                    )
                ]
            )
        if len(found) > 1:
            raise LoadError(
                [
                    SettingsError(
                        locations=[Location(str(p)) for p in found],
                        message="more than one settings file; keep exactly one",
                    )
                ]
            )
        return cls.from_file(found[0])

    @classmethod
    def from_file(cls, path: str | Path) -> Settings:
        """Load settings from path; the format comes from the file extension."""
        path = Path(path)
        filename = str(path)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            raise LoadError(
                [
                    FileReadError(
                        locations=[Location(filename)],
                        message=f"can't read settings file ({e.strerror or e})",
                        root_exception=e,
                    )
                ]
            ) from e

        suffix = path.suffix.lower()
        if suffix == ".toml":
            data = _parse_toml(text, filename)
        elif suffix == ".json":
            data = _parse_json(text, filename)
        else:
            data = _parse_yaml(text, filename)
        return cls.from_dict(data, filename)


def _parse_yaml(text: str, filename: str) -> Any:
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        location = (
            Location(filename, line_number=mark.line + 1, comment=f"position {mark.column + 1}")
            if mark is not None
            else Location(filename)
        )
        problem = getattr(e, "problem", None) or str(e)
        raise LoadError(
            [YAMLError(locations=[location], message=f"invalid YAML: {problem}", root_exception=e)]
        ) from e


def _parse_toml(text: str, filename: str) -> Any:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        # Python 3.14 adds lineno; older versions only have it in the message.
        line = getattr(e, "lineno", None)
        raise LoadError(
            [
                TOMLError(
                    locations=[Location(filename, line_number=line)],
                    message=f"invalid TOML: {getattr(e, 'msg', e)}",
                    root_exception=e,
                )
            ]
        ) from e


def _parse_json(text: str, filename: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise LoadError(
            [
                JSONError(
                    locations=[
                        Location(filename, line_number=e.lineno, comment=f"position {e.colno}")
                    ],
                    message=f"invalid JSON: {e.msg}",
                    root_exception=e,
                )
            ]
        ) from e
