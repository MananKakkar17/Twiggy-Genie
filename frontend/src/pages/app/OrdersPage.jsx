import { useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import OrderTracker from "../../components/shop/OrderTracker.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import usePayments from "../../hooks/usePayments.js";
import { inr, shortId } from "../../lib/money.js";
import { isActive, statusLabel } from "../../lib/orderStages.js";
import { useShop } from "../../state/ShopContext.jsx";

function when(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export default function OrdersPage() {
  usePageTitle("Orders");
  const { orders, ordersLoaded } = useShop();
  const { paid } = usePayments();
  const [chosen, setChosen] = useState(null);
  const selected = orders.find((o) => o.id === chosen) || orders.find((o) => isActive(o.status)) || orders[0] || null;

  return (
    <div className="page stack">
      <div className="page-head">
        <div>
          <h1>Orders</h1>
          <p className="muted">Status updates by itself while an order is on its way.</p>
        </div>
      </div>
      {!ordersLoaded ? (
        <div className="skeleton" style={{ height: 220 }} />
      ) : orders.length === 0 ? (
        <div className="empty card">
          <Icon name="orders" size={28} />
          <h3>No orders yet</h3>
          <p>When you place an order with Genie or from the cart, you can follow it here.</p>
          <Link to="/app" className="btn">
            Ask Genie
          </Link>
        </div>
      ) : (
        <div className="orders-grid">
          <ul className="order-list" aria-label="Your orders">
            {orders.map((order) => (
              <li key={order.id}>
                <button type="button" className="order-row" aria-pressed={selected?.id === order.id} onClick={() => setChosen(order.id)}>
                  <span className="grow">
                    <b>{order.restaurant?.name}</b>
                    <span className="muted">
                      {" "}
                      <span className="mono">#{shortId(order.id)}</span>, {when(order.placed_at)}
                    </span>
                  </span>
                  {paid[order.id] ? <span className="pill pill-ok">Paid</span> : null}
                  <span className={`pill ${order.status === "CANCELLED" ? "pill-danger" : isActive(order.status) ? "pill-ac" : ""}`}>
                    {isActive(order.status) && !paid[order.id] ? "Waiting for payment" : statusLabel(order.status)}
                  </span>
                  <b>{inr(order.total)}</b>
                </button>
              </li>
            ))}
          </ul>
          {selected ? (
            <div className="stack">
              <OrderTracker order={selected} />
              <section className="card">
                <h2 className="card-title">Items</h2>
                <ul className="review-lines">
                  {selected.items.map((item) => (
                    <li key={item.dish_id}>
                      <span>
                        {item.quantity} × {item.name}
                      </span>
                      <b>{inr(item.line_total)}</b>
                    </li>
                  ))}
                </ul>
                <div className="review-total">
                  <span>Total</span>
                  <b>{inr(selected.total)}</b>
                </div>
                <p className="muted">Delivered to {selected.address}</p>
              </section>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
