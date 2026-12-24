import { mcpUrl } from "./config.js";

export async function listMcpTools(token, signal) {
  const response = await fetch(mcpUrl(), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list", params: {} }),
    signal,
  });
  if (!response.ok) throw new Error(`MCP answered ${response.status}`);
  const text = await response.text();
  const json = text.trimStart().startsWith("{") ? text : (text.match(/^data: (.*)$/m) || [])[1];
  const body = JSON.parse(json);
  if (!body.result?.tools) throw new Error("MCP sent no tool list");
  return body.result.tools.map((tool) => ({ name: tool.name, description: tool.description || "" }));
}
