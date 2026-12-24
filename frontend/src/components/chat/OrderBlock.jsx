import { Link } from "react-router-dom";
import { inr, minutes, shortId } from "../../lib/money.js";
import { statusLabel } from "../../lib/orderStages.js";
import Icon from "../Icon.jsx";

export default function OrderBlock({ block }) {
  const { order, placed } = block;
  const cancelled = order.status === "CANCELLED";
  return (
    <article className={`order-card ${cancelled ? "is-cancelled" : ""}`} aria-label="Order">
      <span className={`order-icon ${cancelled ? "is-bad" : ""}`}>
        <Icon name={cancelled ? "x" : "check"} size={20} strokeWidth={2.4} />
      </span>
      <div className="grow">
        <b>
          {placed ? "Order placed" : statusLabel(order.status)} <span className="mono muted">#{shortId(order.id)}</span>
        </b>
        <p className="muted">
          {order.restaurant?.name}, {inr(order.total)}
          {cancelled || order.status === "DELIVERED" ? "" : `, about ${minutes(order.eta_minutes_remaining)} to go`}
        </p>
      </div>
      <Link to="/app/orders" className="btn btn-sm btn-quiet">
        Track order
      </Link>
    </article>
  );
}
