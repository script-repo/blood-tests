import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const server = new McpServer({
  name: "ts-mcp",
  version: "0.1.0",
});

server.tool(
  "add",
  "Add two integers.",
  { a: z.number().int(), b: z.number().int() },
  async ({ a, b }) => ({
    content: [{ type: "text", text: String(a + b) }],
  }),
);

server.tool(
  "echo",
  "Echo the input text.",
  { text: z.string() },
  async ({ text }) => ({
    content: [{ type: "text", text }],
  }),
);

server.tool(
  "word_count",
  "Count whitespace-separated words.",
  { text: z.string() },
  async ({ text }) => {
    const trimmed = text.trim();
    const count = trimmed === "" ? 0 : trimmed.split(/\s+/).length;
    return {
      content: [{ type: "text", text: String(count) }],
    };
  },
);

const transport = new StdioServerTransport();
await server.connect(transport);
