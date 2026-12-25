import { Link } from "react-router-dom";
import { methodLabel } from "../../lib/payments.js";
import { inr, shortId } from "../../lib/money.js";

const COLOURS = ["var(--ac)", "var(--peach)", "var(--navy)", "var(--veg)"];
const SPARKS = Array.from({ length: 16 }, (_, i) => {
  const angle = (i / 16) * Math.PI * 2 + (i % 2 ? 0.12 : 0);
  const reach = 96 + (i % 3) * 22;
  return {
    dx: Math.round(Math.cos(angle) * reach),
    dy: Math.round(Math.sin(angle) * reach),
    delay: 0.28 + (i % 4) * 0.03,
    colour: COLOURS[i % COLOURS.length],
    size: 7 + (i % 3) * 2,
  };
});

function paidAt(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export default function PaySuccess({ order, entry, onDone }) {
  return (
    <div className="pay-done" role="status">
      <div className="pay-burst" aria-hidden="true">
        <span className="pay-ring pay-ring-1" />
        <span className="pay-ring pay-ring-2" />
        {SPARKS.map((spark, i) => (
          <i
            key={i}
            className="pay-spark"
            style={{
              "--dx": `${spark.dx}px`,
              "--dy": `${spark.dy}px`,
              "--delay": `${spark.delay}s`,
              "--colour": spark.colour,
              "--size": `${spark.size}px`,
            }}
          />
        ))}
        <svg className="pay-check" viewBox="0 0 80 80" width="96" height="96">
          <circle className="pay-check-disc" cx="40" cy="40" r="36" />
          <path className="pay-check-tick" d="M25 41.5l10.5 10.5L56 29" />
        </svg>
      </div>
      <h2 className="pay-done-title">Payment successful</h2>
      <p className="pay-done-sub">Your order is placed. The restaurant has it.</p>
      <p className="pay-amount mono">{inr(order.total)}</p>
      <dl className="pay-receipt">
        <div>
          <dt>Order</dt>
          <dd>
            {order.restaurant?.name} <span className="mono muted">#{shortId(order.id)}</span>
          </dd>
        </div>
        <div>
          <dt>Method</dt>
          <dd>{methodLabel(entry.method)} (demo)</dd>
        </div>
        <div>
          <dt>Reference</dt>
          <dd className="mono">{entry.reference}</dd>
        </div>
        <div>
          <dt>Paid</dt>
          <dd>{paidAt(entry.paidAt)}</dd>
        </div>
      </dl>
      <div className="pay-done-actions">
        <Link to="/app/orders" className="btn">
          Track order
        </Link>
        <button type="button" className="btn btn-quiet" onClick={onDone}>
          Done
        </button>
      </div>
    </div>
  );
}
