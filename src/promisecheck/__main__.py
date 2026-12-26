"""Commands: python -m promisecheck build | plant | pick | label | agreement | perfect"""

import argparse
import sys
from pathlib import Path

from promisecheck.build import build
from promisecheck.data import read_json
from promisecheck.label import LABELS, SET_FILE, agreement, label, write_label_set
from promisecheck.perfect import perfect
from promisecheck.plant import plant


def main() -> int:
    parser = argparse.ArgumentParser(prog="promisecheck")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="rebuild records and split, and check the numbers")
    commands.add_parser("plant", help="plant failures and count them")
    commands.add_parser("pick", help="pick the 120 chats to label")
    page = commands.add_parser("label", help="open the labeling page")
    page.add_argument("--look", type=int, choices=(1, 2), default=1)
    page.add_argument("--port", type=int, default=8765)
    page.add_argument("--labels", type=Path, default=LABELS, help="folder for the labels")
    commands.add_parser("agreement", help="compare the first and second look")
    test_rules = commands.add_parser("perfect", help="test the checker with perfect claims")
    test_rules.add_argument("split", choices=("fit", "tune"))
    args = parser.parse_args()
    if args.command == "perfect":
        return 0 if perfect(args.split) else 1
    if args.command == "plant":
        plant()
        return 0
    if args.command == "pick":
        write_label_set()
        return 0
    if args.command == "label":
        label(args.look, args.port, args.labels)
        return 0
    if args.command == "agreement":
        agree, both = agreement(LABELS, read_json(SET_FILE))
        print(f"{agree} of {both} chats agree. The goal is at least 45 of 50.")
        return 0
    return 0 if build() else 1


if __name__ == "__main__":
    sys.exit(main())
