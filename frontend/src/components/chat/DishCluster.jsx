import { Link } from "react-router-dom";
import { reasonSentence } from "../../lib/money.js";
import DishCard from "../shop/DishCard.jsx";
import Icon from "../Icon.jsx";

export function SkippedNotice({ item }) {
  return (
    <div className="notice notice-warn skipped" role="note">
      <Icon name="shield" size={18} />
      <div>
        <b>Skipped {item.name}</b>
        <p>{reasonSentence(item.reasons)}, so Genie can't add it for you.</p>
      </div>
    </div>
  );
}

export default function DishCluster({ block }) {
  const { restaurant, dishes, skipped, more, hidden_count: hidden, orderable } = block;
  return (
    <div className="cluster">
      {restaurant ? (
        <p className="cluster-head">
          <Link to={`/app/restaurant/${restaurant.id}`} className="link-subtle">
            <b>{restaurant.name}</b>
          </Link>
          <span className="muted">
            , {restaurant.cuisine}, {restaurant.rating}
          </span>
          <Icon name="star" size={13} />
          <span className={`pill ${restaurant.is_open ? "" : "pill-danger"}`}>{restaurant.is_open ? "Open" : "Closed"}</span>
        </p>
      ) : null}
      {orderable === false ? (
        <p className="notice notice-danger">
          <Icon name="alert" size={16} />
          This restaurant can't take orders right now.
        </p>
      ) : null}
      {skipped.map((item) => (
        <SkippedNotice key={item.id} item={item} />
      ))}
      {dishes.length ? (
        <div className="cluster-grid">
          {dishes.map((dish) => (
            <DishCard key={dish.id} dish={dish} compact />
          ))}
        </div>
      ) : null}
      {more > 0 ? (
        <p className="muted cluster-more">
          {more} more {more === 1 ? "dish" : "dishes"} not shown. Ask Genie to narrow it down.
        </p>
      ) : null}
      {hidden > skipped.length ? (
        <p className="muted cluster-more">
          {hidden - skipped.length} more {hidden - skipped.length === 1 ? "dish is" : "dishes are"} hidden because of your profile.
        </p>
      ) : null}
    </div>
  );
}
