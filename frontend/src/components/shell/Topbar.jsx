import { useState } from "react";
import { Link } from "react-router-dom";
import { PERSONAS, allergenLabel, dietLabel, matchPersona } from "../../lib/personas.js";
import { inr } from "../../lib/money.js";
import { useAuth } from "../../state/AuthContext.jsx";
import { useToast } from "../../state/ToastContext.jsx";
import Icon from "../Icon.jsx";
import VegMark from "../VegMark.jsx";

export function GuardrailChips({ profile }) {
  const veg = profile.diet === "veg" || profile.diet === "jain" || profile.diet === "eggetarian";
  return (
    <ul className="chips" aria-label="Rules Genie follows for you">
      <li className="pill pill-ac">
        <VegMark type={veg ? "veg" : "nonveg"} />
        {dietLabel(profile.diet)}
      </li>
      {profile.allergens.map((a) => (
        <li key={a} className="pill pill-ac">
          <Icon name="shield" size={14} />
          {allergenLabel(a)}
        </li>
      ))}
      <li className="pill pill-ac">
        <Icon name="bag" size={14} />
        Budget {inr(profile.budget)}
      </li>
    </ul>
  );
}

function PersonaSwitch({ profile }) {
  const { saveProfile } = useAuth();
  const toast = useToast();
  const [busy, setBusy] = useState(null);
  const current = matchPersona(profile);

  const apply = async (persona) => {
    if (busy || current?.id === persona.id) return;
    setBusy(persona.id);
    try {
      await saveProfile({
        ...persona.profile,
        city: profile.city,
        locality: profile.locality,
        address_line: profile.address_line,
      });
      toast(`Genie now follows the ${persona.label} profile.`, { tone: "success" });
    } catch (error) {
      toast(error.message, { tone: "error", title: "Could not switch profile" });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="persona-switch" role="group" aria-label="Test persona">
      <span className="persona-label">Test persona</span>
      {PERSONAS.map((persona) => (
        <button
          key={persona.id}
          type="button"
          className="chip"
          aria-pressed={current?.id === persona.id}
          disabled={Boolean(busy)}
          onClick={() => apply(persona)}
        >
          {busy === persona.id ? <span className="spinner" aria-hidden="true" /> : null}
          {persona.label}
        </button>
      ))}
    </div>
  );
}

export default function Topbar({ mcp }) {
  const { user } = useAuth();
  const profile = user.profile;
  return (
    <header className="topbar">
      {user.is_eval ? <PersonaSwitch profile={profile} /> : null}
      <div className="topbar-row">
        <GuardrailChips profile={profile} />
        <span className="grow" />
        <Link to="/app/profile" className="pill">
          <Icon name="pin" size={14} />
          {profile.locality ? `${profile.locality}, ` : ""}
          {profile.city}
        </Link>
        <Link to="/app/connect" className="pill" title="Genie calls Twiggy's own MCP tools">
          <span className={`dot ${mcp.phase === "up" ? "" : mcp.phase === "down" ? "dot-off" : "dot-wait"}`} />
          {mcp.phase === "up"
            ? `MCP connected, ${mcp.tools.length} tools`
            : mcp.phase === "down"
              ? "MCP unreachable"
              : "Checking MCP"}
        </Link>
      </div>
    </header>
  );
}
