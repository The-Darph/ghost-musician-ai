"""Command-line entry point for Ghost Musician."""

import argparse
from importlib.metadata import version
from typing import Optional, Sequence


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Handle command-line arguments and return the process exit status."""
    parser = argparse.ArgumentParser(
        prog="ghost-musician",
        description="Ghost Musician MIDI performance tools",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('ghost-musician')}",
    )
    parser.parse_args(argv)
    parser.print_help()
    return 0
