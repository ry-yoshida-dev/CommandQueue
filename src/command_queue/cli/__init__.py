import sys

from ..home import Home
from .application import Application


def main() -> None:
    """Run the ``command-queue`` command."""
    sys.exit(Application(Home.locate()).run(sys.argv[1:]))


__all__ = ["Application", "main"]
