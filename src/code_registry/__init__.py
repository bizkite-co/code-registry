"""Catalog, search, and LLMs.txt export for local code tools."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("code-registry")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
