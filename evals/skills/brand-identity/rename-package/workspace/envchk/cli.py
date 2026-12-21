import sys

from envchk.checks import run_all


def main(argv=None):
    return run_all(argv or sys.argv[1:])
