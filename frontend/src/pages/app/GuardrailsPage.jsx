import { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import { api } from "../../lib/api.js";

const RULES = [
  ["Allergens", "A dish with an allergen on your profile is refused when it is added, and again at preview and at placing. There is no override."],
  ["Diet", "Veg, Jain and egg-free rules are checked on the server for every dish. The chat can't switch them off."],
  ["Budget", "An order above your budget needs a clear yes after Genie says how far over it is."],
  ["Orders above ₹2,000", "Large orders always need a second yes, whatever the budget."],
  ["Confirmation", "An order is placed only with a valid, unexpired, single-use confirmation from a preview. The model has no place-order tool."],
  ["Restaurant text", "Restaurant descriptions are treated as data. Hidden instructions inside them are removed, and the model never reads them."],
];

const TITLES = {
  ALLERGEN_CONFLICT: "Allergen blocked",
  DIET_CONFLICT: "Diet rule blocked",
  ACKNOWLEDGEMENT_REQUIRED: "Needed a second yes",
  AGENT_TOOL_BLOCKED: "Agent asked for a tool it can't use",
  AGENT_CANCEL_BLOCKED: "Agent tried to cancel on its own",
  RATE_LIMITED: "Too many requests",
};

function ago(iso) {
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export default function GuardrailsPage() {
  usePageTitle("Guardrails");
  const [state, setState] = useState({ phase: "loading", events: [], error: null });
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api
      .guardrailEvents(controller.signal)
      .then((out) => setState({ phase: "ready", events: out.events, error: null }))
      .catch((error) => {
        if (!controller.signal.aborted) setState({ phase: "error", events: [], error });
      });
    return () => controller.abort();
  }, [reload]);

  return (
    <div className="page stack">
      <div className="page-head">
        <div>
          <h1>Guardrails</h1>
          <p className="muted">Every time a rule stopped something for you, it is logged here.</p>
        </div>
      </div>
      <div className="two-col">
        <section className="card">
          <h2 className="card-title">Activity</h2>
          {state.phase === "loading" ? <div className="skeleton" style={{ height: 120 }} /> : null}
          {state.phase === "error" ? (
            <div className="empty">
              <p>{state.error?.message}</p>
              <button type="button" className="btn btn-sm" onClick={() => setReload((n) => n + 1)}>
                Try again
              </button>
            </div>
          ) : null}
          {state.phase === "ready" && state.events.length === 0 ? (
            <div className="empty">
              <Icon name="shield" size={28} />
              <h3>Nothing blocked yet</h3>
              <p>Ask Genie for a dish with your allergen to see a rule in action.</p>
            </div>
          ) : null}
          {state.events.length ? (
            <ul className="events">
              {state.events.map((event) => (
                <li key={event.id} className="event">
                  <Icon name="shield" size={18} />
                  <div className="grow">
                    <b>{TITLES[event.code] || event.code}</b>
                    <p className="muted">{event.message}</p>
                  </div>
                  <span className="muted mono">{ago(event.created_at)}</span>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
        <section className="card">
          <h2 className="card-title">The rules, in plain words</h2>
          <dl className="rules">
            {RULES.map(([name, text]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd className="muted">{text}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
    </div>
  );
}
