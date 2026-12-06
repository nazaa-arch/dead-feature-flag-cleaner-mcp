export interface McpToolSchema {
  name: string;
  description: string;
  inputSchema: {
    type: "object";
    properties: Record<
      string,
      {
        type: string;
        description: string;
      }
    >;
    required: string[];
  };
}

export interface FlagOccurrence {
  flag: string;
  line: number;
  column: number;
  pattern: string;
  negated: boolean;
}

export interface PruneResult {
  flag: string;
  value: boolean;
  replacements: number;
  code: string;
}

export const MCP_SERVER_INFO = {
  name: "dead-feature-flag-cleaner-mcp",
  version: "1.0.0",
  protocolVersion: "2024-11-05",
} as const;

export const MCP_TOOLS: readonly McpToolSchema[] = [
  {
    name: "scan_flags",
    description:
      "Scan Python source code for feature-flag checks (FLAGS['x'], FLAGS.get('x'), is_enabled('x'), etc.) and return exact locations.",
    inputSchema: {
      type: "object",
      properties: {
        source: {
          type: "string",
          description: "Python source code to inspect for feature flag usages.",
        },
      },
      required: ["source"],
    },
  },
  {
    name: "prune_flag",
    description:
      "Deterministically prune a stale boolean feature flag from Python source code using AST transformation, keeping only the winning branch.",
    inputSchema: {
      type: "object",
      properties: {
        source: {
          type: "string",
          description: "Python source code containing the feature flag.",
        },
        flag_name: {
          type: "string",
          description: "Exact name of the stale feature flag to resolve.",
        },
        flag_value: {
          type: "boolean",
          description: "Resolved boolean value of the flag (true or false).",
        },
      },
      required: ["source", "flag_name", "flag_value"],
    },
  },
] as const;
