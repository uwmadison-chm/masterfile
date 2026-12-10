from importlib.metadata import version as _version

from .masterfile import load

__version__ = _version("masterfile")
__package_version__ = f"masterfile {__version__}"

__all__ = ["__version__", "load"]
