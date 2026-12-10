"""
Masterfile settings, read from settings.yml in the masterfile directory.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .errors import FileReadError, LoadError, Location, SettingsError, YAMLError

SETTINGS_FILENAME = "settings.yml"

KNOWN_KEYS = ("index_column", "components", "orderings")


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
    def from_dict(cls, data: Any, filename: str = SETTINGS_FILENAME) -> Settings:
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
    def from_file(cls, path: str | Path) -> Settings:
        filename = str(path)
        try:
            with open(path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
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
        except yaml.YAMLError as e:
            mark = getattr(e, "problem_mark", None)
            location = (
                Location(filename, line_number=mark.line + 1, comment=f"position {mark.column + 1}")
                if mark is not None
                else Location(filename)
            )
            problem = getattr(e, "problem", None) or str(e)
            raise LoadError(
                [
                    YAMLError(
                        locations=[location], message=f"invalid YAML: {problem}", root_exception=e
                    )
                ]
            ) from e
        return cls.from_dict(data, filename)
