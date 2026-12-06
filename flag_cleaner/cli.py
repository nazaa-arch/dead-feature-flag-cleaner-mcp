"""Command-line interface for Dead Feature-Flag Cleaner MCP."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .ast_pruner import prune_source, scan_directory, scan_source
from .mcp_server import McpServer


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="flag-cleaner",
        description="Scan and deterministically prune stale Python feature flags, or run as an MCP stdio server.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan_cmd = sub.add_parser("scan", help="Scan a Python file or directory for feature flags.")
    scan_cmd.add_argument("target", help="Path to a .py file or directory.")

    prune_cmd = sub.add_parser("prune", help="Prune a stale feature flag from a Python file.")
    prune_cmd.add_argument("file", help="Path to the Python file.")
    prune_cmd.add_argument("--flag", required=True, help="Feature flag name to prune.")
    prune_cmd.add_argument(
        "--value",
        required=True,
        choices=["true", "false"],
        help="Resolved boolean value of the flag.",
    )
    prune_cmd.add_argument("--in-place", action="store_true", help="Overwrite the file in place.")

    sub.add_parser("serve", help="Run the stdio JSON-RPC 2.0 MCP server.")

    args = parser.parse_args(argv)

    if args.command == "serve":
        McpServer().serve_stdio()
        return 0

    if args.command == "scan":
        target = Path(args.target)
        if target.is_dir():
            matches = scan_directory(target)
        else:
            matches = scan_source(target.read_text(encoding="utf-8"), filename=str(target))
        print(json.dumps([m.to_dict() for m in matches], indent=2))
        return 0

    if args.command == "prune":
        path = Path(args.file)
        source = path.read_text(encoding="utf-8")
        result = prune_source(source, flag_name=args.flag, flag_value=(args.value == "true"))
        if args.in_place:
            path.write_text(result.code, encoding="utf-8")
        else:
            sys.stdout.write(result.code)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
