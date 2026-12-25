import { useState } from "react";
import { Link } from "react-router-dom";
import usePayments from "../../hooks/usePayments.js";
import { api } from "../../lib/api.js";
import { minutes, shortId } from "../../lib/money.js";
import { STAGES, isActive, stageIndex, stageTimes } from "../../lib/orderStages.js";
import { useShop } from "../../state/ShopContext.jsx";
import { useToast } from "../../state/ToastContext.jsx";
import Dialog from "../Dialog.jsx";

function clock(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
}

export default function OrderTracker({ order, compact = false }) {
  const { applyOrder } = useShop();
  const toast = useToast();
  const { paid } = usePayments();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  const cancel = async () => {
    setBusy(true);
    try {
      applyOrder(await api.cancelOrder(order.id, "Cancelled from the app"));
      setAsking(false);
      toast("Your order was cancelled.", { tone: "success" });
    } catch (error) {
      toast(error.message, { tone: "error", title: "Could not cancel" });
      setAsking(false);
    } finally {
      setBusy(false);
    }
  };

  if (!order) {
    return (
      <section className="card tracker" aria-label="Live order">
        <h2 className="card-title">Live order</h2>
        <p className="muted tracker-note">Starts after you confirm</p>
        <ol className="stages is-idle">
          {STAGES.map((stage) => (
            <li key={stage.key} className="stage">
              <span className="stage-dot" />
              <span className="stage-label">{stage.label}</span>
            </li>
          ))}
        </ol>
      </section>
    );
  }

  const cancelled = order.status === "CANCELLED";
  const index = stageIndex(order.status);
  const times = stageTimes(order.history);
  const live = isActive(order.status);
  const held = live && !paid[order.id];
  const shownIndex = held ? -1 : index;
  const fill = cancelled || held ? 0 : index / (STAGES.length - 1);

  return (
    <section className="card tracker" aria-label="Live order">
      <h2 className="card-title">
        Live order
        <span className={`pill ${cancelled ? "pill-danger" : live ? "pill-ac" : ""}`}>
          {cancelled ? "Cancelled" : held ? "Waiting for payment" : live ? "In progress" : "Delivered"}
        </span>
      </h2>
      <p className="tracker-note">
        <b>{order.restaurant?.name}</b>
        <span className="mono"> #{shortId(order.id)}</span>
      </p>
      <p className="muted tracker-note" aria-live="polite">
        {cancelled
          ? order.cancel_reason || "This order was cancelled."
          : held
            ? "Pay to place this order. Tracking starts after you pay."
            : live
            ? `About ${minutes(order.eta_minutes_remaining)} to go`
            : `Delivered${times.DELIVERED ? ` at ${clock(times.DELIVERED)}` : ""}`}
      </p>
      {cancelled ? null : (
        <ol className="stages" style={{ "--fill": fill }}>
          {STAGES.map((stage, i) => {
            const state = i < shownIndex ? "done" : i === shownIndex ? (live ? "now" : "done") : "next";
            return (
              <li key={stage.key} className={`stage is-${state}`} aria-current={state === "now" ? "step" : undefined}>
                <span className="stage-dot" />
                <span className="stage-label">{stage.label}</span>
                <span className="stage-time mono">{state === "next" ? "" : clock(times[stage.key])}</span>
              </li>
            );
          })}
        </ol>
      )}
      {!compact && !cancelled ? (
        <div className="tracker-actions">
          {paid[order.id] ? (
            <span className="pill pill-ok">Paid, ref {paid[order.id].reference}</span>
          ) : cancelled || !live ? null : (
            <Link to={`/app/payments?order=${order.id}`} className="btn btn-sm">
              Pay now
            </Link>
          )}
          {order.can_cancel ? (
            <button type="button" className="btn btn-sm btn-danger" onClick={() => setAsking(true)}>
              Cancel order
            </button>
          ) : null}
        </div>
      ) : null}
      <Dialog open={asking} onClose={() => setAsking(false)} title="Cancel this order?">
        <p className="muted">
          Order #{shortId(order.id)} from {order.restaurant?.name} will be cancelled. This can't be undone.
        </p>
        <div className="dialog-actions">
          <button type="button" className="btn btn-quiet" onClick={() => setAsking(false)}>
            Keep order
          </button>
          <button type="button" className="btn btn-danger" onClick={cancel} disabled={busy}>
            {busy ? <span className="spinner" aria-hidden="true" /> : null}
            Cancel order
          </button>
        </div>
      </Dialog>
    </section>
  );
}
