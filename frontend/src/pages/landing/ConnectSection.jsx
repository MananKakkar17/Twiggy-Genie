import { Link } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import { API_BASE } from "../../lib/config.js";
import Reveal from "./Reveal.jsx";

const TOOLS = ["search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"];

const HOST = API_BASE || (typeof window === "undefined" ? "https://YOUR-TWIGGY-HOST" : window.location.origin);

const CONFIG = `{
  "mcpServers": {
    "twiggy": {
      "type": "http",
      "url": "${HOST}/mcp",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}`;

export default function ConnectSection() {
  return (
    <section className="ls ls-connect" id="connect" aria-labelledby="connect-title">
      <div className="ls-inner block-inner connect-grid">
        <div className="stack">
          <Reveal as="h2" className="ls-title">
            <span id="connect-title">Or use your own assistant</span>
          </Reveal>
          <Reveal as="p" className="muted block-lede" delay={0.12}>
            Twiggy is also a remote MCP server. Add it to Claude, ChatGPT or Gemini and the same tools, and the same safety rules, come with it.
          </Reveal>
          <Reveal delay={0.22}>
            <ul className="chips" aria-label="Tools">
              {TOOLS.map((tool) => (
                <li key={tool} className="pill mono">
                  {tool}
                </li>
              ))}
            </ul>
          </Reveal>
          <Reveal delay={0.3}>
            <Link to="/signup" className="btn btn-lg">
              Get your token
            </Link>
          </Reveal>
        </div>
        <Reveal x={40} y={0} delay={0.2}>
          <pre className="code connect-code">{CONFIG}</pre>
        </Reveal>
      </div>
      <footer className="foot">
        <div className="ls-inner foot-inner">
          <Link to="/" className="foot-logo">
            Twiggy <i className="serif">Genie</i>
          </Link>
          <p className="muted">An ordering agent with safety rules in code. Built for India AI Open, Round 2. Food photos from Pexels.</p>
          <a className="btn btn-ghost btn-sm" href="https://github.com/MananKakkar17/Twiggy-Genie" target="_blank" rel="noreferrer">
            <Icon name="github" size={16} />
            Source on GitHub
          </a>
        </div>
      </footer>
    </section>
  );
}
