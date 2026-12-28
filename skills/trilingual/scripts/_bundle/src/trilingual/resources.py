"""Resolve runtime files relative to this installation, never to the caller."""

from pathlib import Path


def resource_root() -> Path:
    """Wheels carry resources inside trilingual, checkouts and Skills beside src."""
    package = Path(__file__).resolve().parent
    if (package / "data" / "lexicons").is_dir():
        return package
    if package.parent.name == "src":
        return package.parent.parent
    raise FileNotFoundError("Trilingual resources are missing. Reinstall the package.")
