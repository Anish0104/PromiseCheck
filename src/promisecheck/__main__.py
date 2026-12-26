"""Commands: python -m promisecheck build"""

import argparse
import sys

from promisecheck.build import build


def main() -> int:
    parser = argparse.ArgumentParser(prog="promisecheck")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="rebuild records and split, and check the numbers")
    parser.parse_args()
    return 0 if build() else 1


if __name__ == "__main__":
    sys.exit(main())
