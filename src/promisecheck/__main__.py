"""Commands: python -m promisecheck build | plant"""

import argparse
import sys

from promisecheck.build import build
from promisecheck.plant import plant


def main() -> int:
    parser = argparse.ArgumentParser(prog="promisecheck")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="rebuild records and split, and check the numbers")
    commands.add_parser("plant", help="plant failures and count them")
    args = parser.parse_args()
    if args.command == "plant":
        plant()
        return 0
    return 0 if build() else 1


if __name__ == "__main__":
    sys.exit(main())
