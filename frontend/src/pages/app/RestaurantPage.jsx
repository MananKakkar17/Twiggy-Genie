import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import Workspace from "../../components/shell/Workspace.jsx";
import { SkippedNotice } from "../../components/chat/DishCluster.jsx";
import DishCard from "../../components/shop/DishCard.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import { api } from "../../lib/api.js";
import { minutes } from "../../lib/money.js";

export default function RestaurantPage() {
  const { id } = useParams();
  const [state, setState] = useState({ phase: "loading", menu: null, error: null });
  const [q, setQ] = useState("");
  const [vegOnly, setVegOnly] = useState(false);
  const [reload, setReload] = useState(0);
  usePageTitle(state.menu?.restaurant.name || "Restaurant");

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api
        .menu(id, { q: q.trim(), veg_only: vegOnly }, controller.signal)
        .then((menu) => setState({ phase: "ready", menu, error: null }))
        .catch((error) => {
          if (!controller.signal.aborted) setState({ phase: "error", menu: null, error });
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [id, q, vegOnly, reload]);

  const { phase, menu, error } = state;
  const restaurant = menu?.restaurant;

  return (
    <Workspace>
      <div className="stack restaurant">
        <Link to="/app/browse" className="btn-link back">
          Back to Browse
        </Link>
        {phase === "error" ? (
          <div className="empty card">
            <Icon name="alert" size={28} />
            <h3>{error?.code === "RESTAURANT_NOT_FOUND" ? "That restaurant doesn't exist" : "Couldn't load this menu"}</h3>
            <p>{error?.message}</p>
            {error?.code === "RESTAURANT_NOT_FOUND" ? (
              <Link to="/app/browse" className="btn">
                Browse restaurants
              </Link>
            ) : (
              <button type="button" className="btn" onClick={() => setReload((n) => n + 1)}>
                Try again
              </button>
            )}
          </div>
        ) : null}
        {phase === "loading" ? <div className="skeleton" style={{ height: 140 }} /> : null}
        {restaurant ? (
          <>
            <header className="restaurant-head card">
              <div className="grow">
                <h1>{restaurant.name}</h1>
                <p className="muted">
                  {restaurant.cuisine}, {restaurant.rating} stars, {restaurant.distance_km} km away, about {minutes(restaurant.eta_minutes)}
                </p>
                <p className="muted">Open {restaurant.open_hours}</p>
              </div>
              <span className={`pill ${restaurant.is_open ? "pill-ac" : "pill-danger"}`}>{restaurant.is_open ? "Open now" : "Closed right now"}</span>
            </header>
            {!menu.orderable ? (
              <p className="notice notice-danger">
                <Icon name="alert" size={18} />
                {menu.orderable_note || "This restaurant can't take orders right now."}
              </p>
            ) : null}
            <div className="row menu-tools">
              <div className="field grow">
                <label htmlFor="menu-q" className="sr-only">
                  Search this menu
                </label>
                <input id="menu-q" type="search" className="input" placeholder="Search this menu" value={q} onChange={(e) => setQ(e.target.value)} maxLength={100} />
              </div>
              <label className="switch">
                <input type="checkbox" checked={vegOnly} onChange={(e) => setVegOnly(e.target.checked)} />
                Veg only
              </label>
            </div>
            {menu.dishes.length ? (
              <div className="dish-grid">
                {menu.dishes.map((dish) => (
                  <DishCard key={dish.id} dish={{ ...dish, restaurant_name: restaurant.name, cuisine: restaurant.cuisine, is_open: menu.orderable }} />
                ))}
              </div>
            ) : (
              <div className="empty card">
                <h3>No dishes match</h3>
                <p>Try a different search, or turn off the veg-only switch.</p>
              </div>
            )}
            {menu.excluded_for_your_profile.length ? (
              <section className="stack" aria-labelledby="skipped-title">
                <h2 id="skipped-title" className="section-title">
                  Hidden for your profile ({menu.excluded_for_your_profile.length})
                </h2>
                <div className="skipped-grid">
                  {menu.excluded_for_your_profile.slice(0, 12).map((item) => (
                    <SkippedNotice key={item.id} item={item} />
                  ))}
                </div>
              </section>
            ) : null}
          </>
        ) : null}
      </div>
    </Workspace>
  );
}
