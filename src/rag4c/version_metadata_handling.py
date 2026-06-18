# File: src/rag4c/__init__.py
from importlib.metadata import version, PackageNotFoundError

try:
    __version__ = version("rag4c")
except PackageNotFoundError:
    __version__ = "0.0.0"
