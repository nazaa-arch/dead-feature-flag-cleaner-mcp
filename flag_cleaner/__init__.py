"""Dead Feature-Flag & Stale Code Cleaner MCP package."""

from .ast_pruner import FlagMatch, PruneResult, prune_source, scan_directory, scan_source
from .mcp_server import McpServer

__all__ = [
    "FlagMatch",
    "PruneResult",
    "McpServer",
    "prune_source",
    "scan_directory",
    "scan_source",
]
