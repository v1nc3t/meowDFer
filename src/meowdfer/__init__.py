"""meowDFer — convert image archives into structured PDF chapters and volumes."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("meowdfer")
except PackageNotFoundError:  # running from source without installing
    __version__ = "unknown"
