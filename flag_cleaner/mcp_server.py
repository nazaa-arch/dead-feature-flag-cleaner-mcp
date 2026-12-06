"""Stdio JSON-RPC 2.0 MCP server for Dead Feature-Flag Cleaner."""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional, TextIO

from .ast_pruner import prune_source, scan_source


MCP_TOOLS = [
    {
        "name": "scan_flags",
        "description": "Scan Python source code for feature-flag checks and return exact locations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Python source code to inspect.",
                }
            },
            "required": ["source"],
        },
    },
    {
        "name": "prune_flag",
        "description": "Deterministically prune a stale boolean feature flag from Python source code using AST.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Python source code."},
                "flag_name": {"type": "string", "description": "Feature flag name."},
                "flag_value": {"type": "boolean", "description": "Resolved boolean value."},
            },
            "required": ["source", "flag_name", "flag_value"],
        },
    },
]


class McpServer:
    """Minimal zero-dependency JSON-RPC 2.0 MCP server over stdio."""

    SERVER_INFO = {
        "name": "dead-feature-flag-cleaner-mcp",
        "version": "1.0.0",
    }
    PROTOCOL_VERSION = "2024-11-05"

    def handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}

        # Notifications do not expect a response
        if method == "notifications/initialized":
            return None

        if method == "initialize":
            return self._ok(
                req_id,
                {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": self.SERVER_INFO,
                },
            )

        if method == "tools/list":
            return self._ok(req_id, {"tools": MCP_TOOLS})

        if method == "tools/call":
            return self._handle_tool_call(req_id, params)

        return self._error(req_id, -32601, f"Method not found: {method}")

    def _handle_tool_call(self, req_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}

        try:
            if tool_name == "scan_flags":
                source = arguments["source"]
                matches = [m.to_dict() for m in scan_source(source)]
                payload = {"count": len(matches), "flags": matches}
                return self._tool_result(req_id, payload)

            if tool_name == "prune_flag":
                source = arguments["source"]
                flag_name = arguments["flag_name"]
                flag_value = bool(arguments["flag_value"])
                result = prune_source(source, flag_name=flag_name, flag_value=flag_value)
                return self._tool_result(req_id, result.to_dict())

            return self._error(req_id, -32602, f"Unknown tool: {tool_name}")
        except (KeyError, SyntaxError, ValueError) as exc:
            return self._error(req_id, -32602, f"Invalid tool parameters: {exc}")

    @staticmethod
    def _ok(req_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    @staticmethod
    def _error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    @staticmethod
    def _tool_result(req_id: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(payload, indent=2),
                    }
                ]
            },
        }

    def serve_stdio(self, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> None:
        for raw_line in stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except json.JSONDecodeError as exc:
                response = self._error(None, -32700, f"Parse error: {exc}")
            else:
                response = self.handle_request(request)

            if response is not None:
                stdout.write(json.dumps(response) + "\n")
                stdout.flush()
