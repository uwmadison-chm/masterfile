from __future__ import annotations

from importlib.metadata import version as _version
from typing import TYPE_CHECKING, Any

__version__ = _version("masterfile")
__package_version__ = f"masterfile {__version__}"

__all__ = ["Masterfile", "__version__", "load"]

if TYPE_CHECKING:
    from .masterfile import Masterfile, load


def __getattr__(name: str) -> Any:
    # Imported lazily so `masterfile --help` and `dos` don't pay for polars.
    if name in ("Masterfile", "load"):
        from . import masterfile

        return getattr(masterfile, name)
    raise AttributeError(f"module 'masterfile' has no attribute {name!r}")
