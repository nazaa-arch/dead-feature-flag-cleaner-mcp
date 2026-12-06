export {
  MCP_SERVER_INFO,
  MCP_TOOLS,
  type FlagOccurrence,
  type McpToolSchema,
  type PruneResult,
} from "./mcp-manifest.js";

export function buildMcpClientConfig(pythonExecutable = "python") {
  return {
    mcpServers: {
      "dead-feature-flag-cleaner": {
        command: pythonExecutable,
        args: ["-m", "flag_cleaner.cli", "serve"],
      },
    },
  };
}
