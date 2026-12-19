"""Argument parser documented by the autoprogram test site."""

import argparse


def build_argparser() -> argparse.ArgumentParser:
    """Build the argument parser of a script."""
    parser = argparse.ArgumentParser(
        description="Convert *catalogs* to a reference catalog.",
        epilog="See the user guide for more.",
    )
    parser.add_argument("repo", help="Butler repository to write to.")
    parser.add_argument("--verbose", action="store_true", help="Log more.")
    output = parser.add_argument_group("Output options")
    output.add_argument(
        "-o", "--output", metavar="FILE", help="Output file (default: %(default)s).", default="out.fits"
    )
    output.add_argument("--hidden", help=argparse.SUPPRESS)
    return parser
