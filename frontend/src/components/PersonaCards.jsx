import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { PERSONAS, allergenLabel, dietLabel } from "../lib/personas.js";
import { inr } from "../lib/money.js";
import { useAuth } from "../state/AuthContext.jsx";
import Icon from "./Icon.jsx";

export default function PersonaCards({ compact = false }) {
  const { startDemo } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");

  const start = async (persona) => {
    if (busy) return;
    setBusy(persona.id);
    setError("");
    try {
      await startDemo(persona.profile);
      navigate("/app");
    } catch (failure) {
      setError(failure.message);
      setBusy(null);
    }
  };

  return (
    <div className="stack">
      <ul className={`persona-grid ${compact ? "is-compact" : ""}`}>
        {PERSONAS.map((persona) => (
          <li key={persona.id} className="persona-card">
            <h3>{persona.label}</h3>
            <p className="muted">{persona.note}</p>
            <ul className="chips" aria-label="Rules for this persona">
              <li className="pill pill-ac">{dietLabel(persona.profile.diet)}</li>
              {persona.profile.allergens.map((a) => (
                <li key={a} className="pill pill-ac">
                  {allergenLabel(a)}
                </li>
              ))}
              <li className="pill pill-ac">Budget {inr(persona.profile.budget)}</li>
            </ul>
            <button type="button" className="btn btn-ghost btn-block" onClick={() => start(persona)} disabled={Boolean(busy)}>
              {busy === persona.id ? <span className="spinner" aria-hidden="true" /> : null}
              Try as this persona
            </button>
          </li>
        ))}
      </ul>
      {error ? (
        <p className="form-error" role="alert">
          <Icon name="alert" size={18} />
          {error}
        </p>
      ) : null}
    </div>
  );
}
