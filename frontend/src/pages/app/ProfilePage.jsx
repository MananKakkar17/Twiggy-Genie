import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import MemoryCard from "../../components/shop/MemoryCard.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import { api } from "../../lib/api.js";
import { allergenLabel, dietLabel } from "../../lib/personas.js";
import { useAuth } from "../../state/AuthContext.jsx";
import { useToast } from "../../state/ToastContext.jsx";

export default function ProfilePage() {
  usePageTitle("Profile");
  const { user, saveProfile, logout } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const p = user.profile;
  const [meta, setMeta] = useState(null);
  const [form, setForm] = useState({
    diet: p.diet,
    allergens: p.allergens,
    city: p.city,
    locality: p.locality || "",
    address_line: p.address_line || "",
    budget: String(p.budget),
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .meta()
      .then(setMeta)
      .catch(() => {});
  }, []);

  const set = (name) => (event) => setForm((f) => ({ ...f, [name]: event.target.value }));
  const localities = meta?.localities?.[form.city] || [];

  const submit = async (event) => {
    event.preventDefault();
    if (busy) return;
    const budget = Math.round(Number(form.budget));
    if (!Number.isFinite(budget) || budget < 1 || budget > 100000) {
      setError("Enter a budget between ₹1 and ₹1,00,000.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await saveProfile({
        diet: form.diet,
        allergens: form.allergens,
        city: form.city,
        budget,
        locality: form.locality || null,
        address_line: form.address_line.trim() || null,
      });
      toast("Genie now follows these rules.", { tone: "success", title: "Profile saved" });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  };

  const toggle = (name) =>
    setForm((f) => ({ ...f, allergens: f.allergens.includes(name) ? f.allergens.filter((a) => a !== name) : [...f.allergens, name] }));

  return (
    <div className="page stack">
      <div className="page-head">
        <div>
          <h1>Profile</h1>
          <p className="muted">
            {user.is_eval ? "Demo account" : user.email}. Genie and the server check every dish against these rules.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-quiet"
          onClick={async () => {
            await logout();
            navigate("/");
          }}
        >
          <Icon name="logout" size={16} />
          Sign out
        </button>
      </div>
      <form className="card stack profile-form" onSubmit={submit} noValidate>
        <div className="split">
          <div className="field">
            <label htmlFor="p-diet">Diet</label>
            <select id="p-diet" className="select" value={form.diet} onChange={set("diet")}>
              {(meta?.diets || ["veg", "jain", "eggetarian", "nonveg"]).map((d) => (
                <option key={d} value={d}>
                  {dietLabel(d)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="p-budget">Default budget (₹)</label>
            <input id="p-budget" className="input" inputMode="numeric" value={form.budget} onChange={set("budget")} />
          </div>
        </div>
        <fieldset className="field fieldset">
          <legend className="label">Allergens Genie must never add</legend>
          <div className="chips">
            {(meta?.allergens || form.allergens).map((a) => (
              <button key={a} type="button" className="chip" aria-pressed={form.allergens.includes(a)} onClick={() => toggle(a)}>
                {allergenLabel(a).replace("No ", "")}
              </button>
            ))}
          </div>
        </fieldset>
        <div className="split">
          <div className="field">
            <label htmlFor="p-city">City</label>
            <select id="p-city" className="select" value={form.city} onChange={(e) => setForm((f) => ({ ...f, city: e.target.value, locality: "" }))}>
              {(meta?.cities || [form.city]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="p-locality">Area</label>
            <select id="p-locality" className="select" value={form.locality} onChange={set("locality")}>
              <option value="">City centre</option>
              {localities.map((l) => (
                <option key={l.name}>{l.name}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="field">
          <label htmlFor="p-address">Address line</label>
          <input id="p-address" className="input" value={form.address_line} onChange={set("address_line")} maxLength={200} />
        </div>
        {error ? (
          <p className="form-error" role="alert">
            <Icon name="alert" size={18} />
            {error}
          </p>
        ) : null}
        <div className="row">
          <button type="submit" className="btn" disabled={busy}>
            {busy ? <span className="spinner" aria-hidden="true" /> : null}
            Save profile
          </button>
          <p className="muted">Saving clears Genie's remembered searches so old results can't slip through.</p>
        </div>
      </form>
      <MemoryCard />
    </div>
  );
}
