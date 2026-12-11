"""Version information for OpenFlowFrames.

Mirrors the lightweight versioning scheme used by the sibling BunkrDownloader
project: a single `version_info` tuple drives the human version string that the
GUI, CLI, and portable release scripts all read. Bump `micro` (or the release
level) here before tagging a release.
"""

from typing import Literal, NamedTuple


class VersionInfo(NamedTuple):
    """Structured representation of a semantic version."""

    major: int
    minor: int
    micro: int
    release_level: Literal["alpha", "beta", "final"]


version_info = VersionInfo(major=0, minor=1, micro=0, release_level="final")
is_prerelease = version_info.release_level != "final"

__author__ = "ZeroHackz"
__title__ = "OpenFlowFrames"
__version__ = (
    f"{version_info.major}.{version_info.minor}.{version_info.micro}"
    + (f"-{version_info.release_level}" if is_prerelease else "")
)


def get_version_string() -> str:
    """Return a formatted string representing the application version."""
    return f"{__title__} v{__version__} by {__author__}"
