import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import { mcpUrl } from "../../lib/config.js";
import { useAuth } from "../../state/AuthContext.jsx";
import { useToast } from "../../state/ToastContext.jsx";

function CopyBox({ label, value, secret = false }) {
  const toast = useToast();
  const [shown, setShown] = useState(!secret);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      toast(`${label} copied.`, { tone: "success" });
    } catch {
      toast("Your browser blocked copying. Select the text and copy it by hand.", { tone: "error" });
    }
  };
  return (
    <div className="field">
      <span className="label">{label}</span>
      <div className="copybox">
        <code>{shown ? value : "•".repeat(32)}</code>
        {secret ? (
          <button type="button" className="icon-btn" onClick={() => setShown((s) => !s)} aria-label={shown ? "Hide token" : "Show token"} aria-pressed={shown}>
            <Icon name="eye" size={18} />
          </button>
        ) : null}
        <button type="button" className="icon-btn" onClick={copy} aria-label={`Copy ${label}`}>
          <Icon name="copy" size={18} />
        </button>
      </div>
    </div>
  );
}

export default function ConnectPage() {
  usePageTitle("Connect");
  const { token } = useAuth();
  const { mcp } = useOutletContext();
  const url = mcpUrl();
  const config = JSON.stringify({ mcpServers: { twiggy: { type: "http", url, headers: { Authorization: "Bearer YOUR_TOKEN" } } } }, null, 2);

  return (
    <div className="page stack">
      <div className="page-head">
        <div>
          <h1>Connect your assistant</h1>
          <p className="muted">Twiggy runs a remote MCP server. Any assistant that supports MCP can search, fill a cart and order, with the same safety rules as Genie.</p>
        </div>
        <span className="pill">
          <span className={`dot ${mcp.phase === "up" ? "" : mcp.phase === "down" ? "dot-off" : "dot-wait"}`} />
          {mcp.phase === "up" ? `Live, ${mcp.tools.length} tools` : mcp.phase === "down" ? "Not reachable" : "Checking"}
        </span>
      </div>
      <div className="two-col">
        <section className="card stack">
          <h2 className="card-title">Your connection</h2>
          <CopyBox label="MCP server URL" value={url} />
          <CopyBox label="Bearer token" value={token} secret />
          <p className="notice notice-warn">
            <Icon name="lock" size={16} />
            This token is you. Anyone who has it can order as you until it expires. Don't paste it into chats or commit it to a repository.
          </p>
          <h3>Config for a client that reads JSON</h3>
          <pre className="code">{config}</pre>
          <p className="muted">Replace YOUR_TOKEN with the token above. Clients that only take a URL and a header work the same way.</p>
        </section>
        <section className="card stack">
          <h2 className="card-title">Tools your assistant gets</h2>
          {mcp.tools.length === 0 ? (
            <p className="muted">{mcp.phase === "down" ? "The tool list could not be loaded. Is the server running?" : "Loading the tool list."}</p>
          ) : (
            <ul className="tool-list">
              {mcp.tools.map((tool) => (
                <li key={tool.name}>
                  <b className="mono">{tool.name}</b>
                  <p className="muted">{tool.description}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
