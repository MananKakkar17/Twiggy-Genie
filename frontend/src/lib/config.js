export const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

export const MCP_PATH = "/mcp";

export function mcpUrl() {
  const base = API_BASE || window.location.origin;
  return `${base}${MCP_PATH}`;
}

export const DEFAULT_TIMEOUT_MS = 20000;
