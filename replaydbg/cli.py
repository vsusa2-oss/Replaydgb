"""Command line interface: `replaydbg show TRACE` and `replaydbg diff A B`."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .diff import first_difference
from .tape import load_events


def _short(value: Any, width: int = 70) -> str:
    text = json.dumps(value, sort_keys=True, default=repr)
    return text if len(text) <= width else text[: width - 3] + "..."


def cmd_show(args: argparse.Namespace) -> int:
    events = load_events(args.trace)
    for ev in events:
        if args.upto is not None and ev.seq > args.upto:
            break
        status = "ERROR" if ev.failed else "ok"
        print(f"#{ev.seq:<3} {ev.kind:<4} {ev.name:<16} [{status}]")
        print(f"       request:  {_short(ev.request)}")
        if ev.failed:
            print(f"       error:    {ev.error['type']}: {ev.error['message']}")
        else:
            print(f"       response: {_short(ev.response)}")
    print(f"\n{len(events)} recorded calls")
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    diff = first_difference(load_events(args.a), load_events(args.b))
    if diff is None:
        print("Traces are identical.")
        return 0
    print(f"First difference at call #{diff['index']}: {diff['reason']}")
    print(f"  a: {_short(diff['a'], 200)}")
    print(f"  b: {_short(diff['b'], 200)}")
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="replaydbg",
        description="Inspect and compare recorded AI agent runs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_show = sub.add_parser("show", help="print the calls in a trace")
    p_show.add_argument("trace")
    p_show.add_argument("--upto", type=int, help="stop after this call number")
    p_show.set_defaults(func=cmd_show)

    p_diff = sub.add_parser("diff", help="find the first difference between two traces")
    p_diff.add_argument("a")
    p_diff.add_argument("b")
    p_diff.set_defaults(func=cmd_diff)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
