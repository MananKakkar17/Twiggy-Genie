import { Link } from "react-router-dom";
import usePayments from "../../hooks/usePayments.js";
import { inr, minutes, shortId } from "../../lib/money.js";
import { statusLabel } from "../../lib/orderStages.js";
import Icon from "../Icon.jsx";

export default function OrderBlock({ block }) {
  const { order, placed } = block;
  const { paid } = usePayments();
  const cancelled = order.status === "CANCELLED";
  const waiting = placed && !cancelled && !paid[order.id];
  const title = waiting ? "Waiting for payment" : placed ? "Order placed" : statusLabel(order.status);
  return (
    <article className={`order-card ${cancelled ? "is-cancelled" : ""} ${waiting ? "is-waiting" : ""}`} aria-label="Order">
      <span className={`order-icon ${cancelled ? "is-bad" : ""} ${waiting ? "is-waiting" : ""}`}>
        <Icon name={cancelled ? "x" : waiting ? "clock" : "check"} size={20} strokeWidth={2.4} />
      </span>
      <div className="grow">
        <b>
          {title} <span className="mono muted">#{shortId(order.id)}</span>
        </b>
        <p className="muted">
          {order.restaurant?.name}, {inr(order.total)}
          {waiting
            ? ". Pay to place it."
            : cancelled || order.status === "DELIVERED"
              ? ""
              : `, about ${minutes(order.eta_minutes_remaining)} to go`}
        </p>
      </div>
      {waiting ? (
        <Link to={`/app/payments?order=${order.id}`} className="btn btn-sm">
          Pay now
        </Link>
      ) : null}
      <Link to="/app/orders" className="btn btn-sm btn-quiet">
        Track order
      </Link>
    </article>
  );
}
