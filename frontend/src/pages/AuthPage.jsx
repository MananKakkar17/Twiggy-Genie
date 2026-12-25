import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import Logo from "../components/Logo.jsx";
import PersonaCards from "../components/PersonaCards.jsx";
import usePageTitle from "../hooks/usePageTitle.js";
import { api } from "../lib/api.js";
import { allergenLabel, dietLabel } from "../lib/personas.js";
import { useAuth } from "../state/AuthContext.jsx";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validate(mode, values) {
  const errors = {};
  if (!EMAIL.test(values.email.trim())) errors.email = "Enter an email like you@example.com.";
  if (mode === "login") {
    if (!values.password) errors.password = "Enter your password.";
    return errors;
  }
  if (!values.name.trim()) errors.name = "Tell us what to call you.";
  if (values.password.length < 8) errors.password = "Use at least 8 characters.";
  const budget = Number(values.budget);
  if (!Number.isFinite(budget) || budget < 1 || budget > 100000) errors.budget = "Enter a budget between ₹1 and ₹1,00,000.";
  return errors;
}

export default function AuthPage({ mode }) {
  const signingUp = mode === "signup";
  usePageTitle(signingUp ? "Create account" : "Sign in");
  const { token, booting, notice, clearNotice, login, signup } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [meta, setMeta] = useState(null);
  const [values, setValues] = useState({
    name: "",
    email: "",
    password: "",
    website: "",
    city: "Bengaluru",
    diet: "veg",
    allergens: [],
    budget: "500",
  });
  const [errors, setErrors] = useState({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!signingUp) return undefined;
    const controller = new AbortController();
    api
      .meta()
      .then(setMeta)
      .catch(() => {});
    return () => controller.abort();
  }, [signingUp]);

  if (token && !booting) return <Navigate to={location.state?.from || "/app"} replace />;

  const set = (name) => (event) => setValues((current) => ({ ...current, [name]: event.target.value }));
  const toggleAllergen = (name) =>
    setValues((current) => ({
      ...current,
      allergens: current.allergens.includes(name) ? current.allergens.filter((a) => a !== name) : [...current.allergens, name],
    }));

  const submit = async (event) => {
    event.preventDefault();
    if (busy) return;
    const found = validate(mode, values);
    setErrors(found);
    setFailure("");
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      if (signingUp) {
        await signup({
          website: values.website,
          email: values.email.trim(),
          password: values.password,
          name: values.name.trim(),
          profile: { diet: values.diet, allergens: values.allergens, city: values.city, budget: Math.round(Number(values.budget)) },
        });
      } else {
        await login(values.email.trim(), values.password);
      }
      navigate(location.state?.from || "/app", { replace: true });
    } catch (error) {
      setFailure(error.message);
      setBusy(false);
    }
  };

  return (
    <main className="auth">
      <div className="auth-side">
        <Link to="/" className="auth-logo" aria-label="Twiggy Genie home">
          <Logo size={38} />
        </Link>
        <h1 className="serif">{signingUp ? "Tell Genie what you can't eat." : "Welcome back."}</h1>
        <p className="muted">
          {signingUp
            ? "Your diet, allergens and budget are saved on your account. The server checks every dish against them, so no chat message can get around them."
            : "Sign in to carry on where you left off, with your cart and orders."}
        </p>
        <ul className="auth-points">
          <li>
            <Icon name="shield" size={18} />
            Never adds a dish with your allergen
          </li>
          <li>
            <Icon name="check" size={18} />
            Orders only after you say yes
          </li>
          <li>
            <Icon name="plug" size={18} />
            Works from Claude, ChatGPT or Gemini
          </li>
        </ul>
      </div>

      <div className="auth-main">
        <form className="auth-card card" onSubmit={submit} noValidate>
          {signingUp ? (
            <div className="hp-field" aria-hidden="true">
              <label htmlFor="website">Leave this empty</label>
              <input id="website" name="x-hp-trap" type="text" tabIndex={-1} autoComplete="off" value={values.website} onChange={set("website")} />
            </div>
          ) : null}
          <h2>{signingUp ? "Create your account" : "Sign in"}</h2>
          {notice ? (
            <p className="notice notice-warn" role="status">
              <Icon name="info" size={16} />
              {notice}
              <button type="button" className="icon-btn" onClick={clearNotice} aria-label="Dismiss">
                <Icon name="x" size={14} />
              </button>
            </p>
          ) : null}
          {signingUp ? (
            <div className="field">
              <label htmlFor="name">Your name</label>
              <input id="name" className="input" autoComplete="name" value={values.name} onChange={set("name")} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "name-error" : undefined} />
              {errors.name ? (
                <p id="name-error" className="field-error">
                  {errors.name}
                </p>
              ) : null}
            </div>
          ) : null}
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" type="email" className="input" autoComplete="email" value={values.email} onChange={set("email")} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "email-error" : undefined} />
            {errors.email ? (
              <p id="email-error" className="field-error">
                {errors.email}
              </p>
            ) : null}
          </div>
          <div className="field">
            <label htmlFor="password">Password</label>
            <input id="password" type="password" className="input" autoComplete={signingUp ? "new-password" : "current-password"} value={values.password} onChange={set("password")} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "password-error" : undefined} />
            {errors.password ? (
              <p id="password-error" className="field-error">
                {errors.password}
              </p>
            ) : null}
          </div>

          {signingUp ? (
            <>
              <div className="split">
                <div className="field">
                  <label htmlFor="city">City</label>
                  <select id="city" className="select" value={values.city} onChange={set("city")}>
                    {(meta?.cities || ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]).map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="diet">Diet</label>
                  <select id="diet" className="select" value={values.diet} onChange={set("diet")}>
                    {(meta?.diets || ["veg", "jain", "eggetarian", "nonveg"]).map((d) => (
                      <option key={d} value={d}>
                        {dietLabel(d)}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <fieldset className="field fieldset">
                <legend className="label">Allergens Genie must never add</legend>
                <div className="chips">
                  {(meta?.allergens || []).map((a) => (
                    <button key={a} type="button" className="chip" aria-pressed={values.allergens.includes(a)} onClick={() => toggleAllergen(a)}>
                      {allergenLabel(a).replace("No ", "")}
                    </button>
                  ))}
                </div>
              </fieldset>
              <div className="field">
                <label htmlFor="budget">Default budget per order (₹)</label>
                <input id="budget" inputMode="numeric" className="input" value={values.budget} onChange={set("budget")} aria-invalid={Boolean(errors.budget)} aria-describedby={errors.budget ? "budget-error" : undefined} />
                {errors.budget ? (
                  <p id="budget-error" className="field-error">
                    {errors.budget}
                  </p>
                ) : null}
              </div>
            </>
          ) : null}

          {failure ? (
            <p className="form-error" role="alert">
              <Icon name="alert" size={18} />
              {failure}
            </p>
          ) : null}
          <button type="submit" className="btn btn-lg btn-block" disabled={busy}>
            {busy ? <span className="spinner" aria-hidden="true" /> : null}
            {signingUp ? "Create account" : "Sign in"}
          </button>
          <p className="muted auth-switch">
            {signingUp ? "Already have an account?" : "New here?"}{" "}
            <Link to={signingUp ? "/login" : "/signup"} state={location.state} className="btn-link">
              {signingUp ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </form>

        <section className="auth-demo" aria-labelledby="demo-title">
          <h2 id="demo-title">Just looking? Start as a demo persona</h2>
          <p className="muted">No sign-up. Each persona has its own diet, allergens and budget, so you can see the safety rules work.</p>
          <PersonaCards compact />
        </section>
      </div>
    </main>
  );
}
