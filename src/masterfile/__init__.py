from importlib.metadata import version as _version

from .masterfile import Masterfile, load

__version__ = _version("masterfile")
__package_version__ = f"masterfile {__version__}"

__all__ = ["Masterfile", "__version__", "load"]
