import { useState } from "react";
import { seconds } from "../../lib/money.js";
import Icon from "../Icon.jsx";

function argsText(args) {
  const entries = Object.entries(args || {});
  if (!entries.length) return "no arguments";
  return JSON.stringify(args, null, 2);
}

export default function ToolTrace({ tools }) {
  const [openId, setOpenId] = useState(null);
  const open = tools.find((t) => t.id === openId);
  return (
    <div className="trace">
      <ul className="trace-pills" aria-label="Tools Genie used">
        {tools.map((tool) => (
          <li key={tool.id}>
            <button
              type="button"
              className={`tool-pill is-${tool.phase}`}
              aria-expanded={openId === tool.id}
              onClick={() => setOpenId(openId === tool.id ? null : tool.id)}
            >
              {tool.phase === "running" ? (
                <span className="spinner" aria-hidden="true" />
              ) : (
                <Icon name={tool.phase === "ok" ? "check" : "x"} size={14} strokeWidth={2.6} />
              )}
              <span className="mono">{tool.name}</span>
              {tool.phase === "running" ? <span className="sr-only">running</span> : null}
              {tool.ms != null ? <span className="mono tool-ms">{seconds(tool.ms)}</span> : null}
              {tool.cached ? <span className="tool-cached">cached</span> : null}
              {tool.phase === "error" ? <span className="tool-code mono">{tool.code || "error"}</span> : null}
            </button>
          </li>
        ))}
      </ul>
      {open ? (
        <div className="trace-detail">
          <p className="muted">Arguments</p>
          <pre>{argsText(open.args)}</pre>
          {open.summary ? (
            <>
              <p className="muted">Result</p>
              <pre>{open.summary}</pre>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
