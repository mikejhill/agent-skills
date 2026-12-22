"""Command-line entry point for envcheck, a tool that inspects a developer machine."""

import argparse
import sys

VERSION = "0.1.0"


def main(argv=None):
    """Parse arguments and run the chosen subcommand."""
    parser = argparse.ArgumentParser(prog="envcheck")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version", help="Print the envcheck version")
    args = parser.parse_args(argv)
    if args.command == "version":
        print(VERSION)
    return 0


if __name__ == "__main__":
    sys.exit(main())
