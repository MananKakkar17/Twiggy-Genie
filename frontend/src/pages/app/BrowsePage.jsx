import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import Workspace from "../../components/shell/Workspace.jsx";
import DishCard from "../../components/shop/DishCard.jsx";
import { GuardrailChips } from "../../components/shell/Topbar.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import { api } from "../../lib/api.js";
import { inr } from "../../lib/money.js";
import { useAuth } from "../../state/AuthContext.jsx";

const PAGE = 12;
const PRICE_MAX = 800;
const DEFAULTS = { q: "", price: PRICE_MAX, eta: 0, cuisines: [], spice: 0, openOnly: true, sort: "relevance" };
const CUISINES = ["South Indian", "North Indian", "Street Food", "Biryani", "Chinese", "Seafood", "Healthy", "Desserts"];
const SORTS = [
  ["relevance", "Best match"],
  ["eta", "Fastest"],
  ["rating", "Top rated"],
  ["price", "Lowest price"],
];

function toParams(filters, offset) {
  return {
    q: filters.q.trim(),
    max_price: filters.price < PRICE_MAX ? filters.price : "",
    max_eta: filters.eta || "",
    cuisine: filters.cuisines,
    min_spice: filters.spice || "",
    open_only: filters.openOnly,
    sort: filters.sort,
    limit: PAGE,
    offset,
    dish_limit: 3,
  };
}

function flatten(results) {
  const dishes = [];
  for (const restaurant of results) {
    for (const dish of restaurant.matching_dishes) {
      dishes.push({ ...dish, restaurant_name: restaurant.name, cuisine: restaurant.cuisine, is_open: restaurant.is_open });
    }
  }
  return dishes;
}

export default function BrowsePage() {
  usePageTitle("Browse");
  const { user } = useAuth();
  const [filters, setFilters] = useState(DEFAULTS);
  const [applied, setApplied] = useState(DEFAULTS);
  const [data, setData] = useState({ dishes: [], total: 0, next: 0 });
  const [phase, setPhase] = useState("loading");
  const [error, setError] = useState(null);
  const [more, setMore] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const latest = useRef(0);

  useEffect(() => {
    const timer = setTimeout(() => setApplied(filters), 300);
    return () => clearTimeout(timer);
  }, [filters]);

  useEffect(() => {
    const id = ++latest.current;
    const controller = new AbortController();
    api
      .restaurants(toParams(applied, 0), controller.signal)
      .then((out) => {
        if (id !== latest.current) return;
        setData({ dishes: flatten(out.results), total: out.total, next: out.count });
        setPhase("ready");
        setError(null);
      })
      .catch((failure) => {
        if (controller.signal.aborted || id !== latest.current) return;
        setError(failure);
        setPhase("error");
      });
    return () => controller.abort();
  }, [applied, reloadKey]);

  const loadMore = async () => {
    setMore(true);
    try {
      const out = await api.restaurants(toParams(applied, data.next));
      setData((current) => {
        const seen = new Set(current.dishes.map((d) => d.id));
        const fresh = flatten(out.results).filter((d) => !seen.has(d.id));
        return { dishes: [...current.dishes, ...fresh], total: out.total, next: current.next + out.count };
      });
    } catch (failure) {
      setError(failure);
    } finally {
      setMore(false);
    }
  };

  const change = (patch) => {
    setPhase("loading");
    setFilters((current) => ({ ...current, ...patch }));
  };
  const changed = JSON.stringify(filters) !== JSON.stringify(DEFAULTS);
  const toggleCuisine = (name) =>
    change({ cuisines: filters.cuisines.includes(name) ? filters.cuisines.filter((c) => c !== name) : [...filters.cuisines, name] });

  return (
    <Workspace>
      <div className="browse">
        <div className="page-head">
          <div>
            <h1>Browse</h1>
            <p className="muted" aria-live="polite">
              {phase === "ready"
                ? `${data.dishes.length} dishes shown, all safe for your profile.`
                : phase === "loading"
                  ? "Finding dishes for you."
                  : ""}
            </p>
          </div>
          <div className="field search">
            <label htmlFor="q" className="sr-only">
              Search dishes
            </label>
            <input id="q" type="search" className="input" placeholder="Search dishes, like biryani or paneer" value={filters.q} onChange={(e) => change({ q: e.target.value })} maxLength={100} />
          </div>
        </div>

        <div className="browse-grid">
          <aside className="filters card" aria-label="Filters">
            <h2 className="card-title">
              <Icon name="filter" size={18} />
              Filters
              {changed ? (
                <button type="button" className="btn-link" onClick={() => change(DEFAULTS)}>
                  Clear
                </button>
              ) : null}
            </h2>
            <div className="field">
              <label htmlFor="price">
                Price up to <b className="mono">{filters.price >= PRICE_MAX ? "any" : inr(filters.price)}</b>
              </label>
              <input id="price" type="range" className="range" min="50" max={PRICE_MAX} step="10" value={filters.price} onChange={(e) => change({ price: Number(e.target.value) })} />
            </div>
            <fieldset className="field fieldset">
              <legend className="label">Delivery time</legend>
              {[
                [0, "Any"],
                [20, "20 min"],
                [30, "30 min"],
                [45, "45 min"],
              ].map(([value, label]) => (
                <label key={value} className="radio">
                  <input type="radio" name="eta" checked={filters.eta === value} onChange={() => change({ eta: value })} />
                  {label}
                </label>
              ))}
            </fieldset>
            <fieldset className="field fieldset">
              <legend className="label">Cuisine</legend>
              {CUISINES.map((name) => (
                <label key={name} className="radio">
                  <input type="checkbox" checked={filters.cuisines.includes(name)} onChange={() => toggleCuisine(name)} />
                  {name}
                </label>
              ))}
            </fieldset>
            <div className="field">
              <label htmlFor="spice">
                Spice level <b className="mono">{filters.spice ? `${filters.spice} and up` : "any"}</b>
              </label>
              <input id="spice" type="range" className="range" min="0" max="5" step="1" value={filters.spice} onChange={(e) => change({ spice: Number(e.target.value) })} />
            </div>
            <label className="switch">
              <input type="checkbox" checked={filters.openOnly} onChange={(e) => change({ openOnly: e.target.checked })} />
              Open now only
            </label>
            <div className="field">
              <label htmlFor="sort">Sort by</label>
              <select id="sort" className="select" value={filters.sort} onChange={(e) => change({ sort: e.target.value })}>
                {SORTS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field locked">
              <span className="label">From your profile, can't be unticked</span>
              <GuardrailChips profile={user.profile} />
              <Link to="/app/profile" className="btn-link">
                Edit profile
              </Link>
            </div>
          </aside>

          <section aria-label="Dishes">
            {phase === "error" ? (
              <div className="empty card">
                <Icon name="alert" size={28} />
                <h3>Couldn't load dishes</h3>
                <p>{error?.message}</p>
                <button type="button" className="btn" onClick={() => setReloadKey((k) => k + 1)}>
                  Try again
                </button>
              </div>
            ) : phase === "loading" ? (
              <div className="dish-grid" aria-busy="true">
                {Array.from({ length: 6 }, (_, i) => (
                  <div key={i} className="skeleton" style={{ height: 300 }} />
                ))}
              </div>
            ) : data.dishes.length === 0 ? (
              <div className="empty card">
                <Icon name="search" size={28} />
                <h3>No dishes match</h3>
                <p>Nothing safe for your profile fits these filters. Loosen the price, time or spice and try again.</p>
                <button type="button" className="btn" onClick={() => change(DEFAULTS)}>
                  Clear all filters
                </button>
              </div>
            ) : (
              <>
                <div className="dish-grid">
                  {data.dishes.map((dish) => (
                    <DishCard key={dish.id} dish={dish} />
                  ))}
                </div>
                {data.next < data.total ? (
                  <div className="more-row">
                    <button type="button" className="btn btn-quiet" onClick={loadMore} disabled={more}>
                      {more ? <span className="spinner" aria-hidden="true" /> : null}
                      Show more restaurants
                    </button>
                  </div>
                ) : null}
              </>
            )}
          </section>
        </div>
      </div>
    </Workspace>
  );
}
