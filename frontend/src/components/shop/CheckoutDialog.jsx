import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api.js";
import { countdown, inr, minutes, plural } from "../../lib/money.js";
import { normalizePreview } from "../../lib/normalize.js";
import useCountdown from "../../hooks/useCountdown.js";
import { useShop } from "../../state/ShopContext.jsx";
import { useToast } from "../../state/ToastContext.jsx";
import Dialog from "../Dialog.jsx";
import Icon from "../Icon.jsx";

export default function CheckoutDialog({ open, onClose }) {
  const { placeFromReview, refreshCart } = useShop();
  const toast = useToast();
  const navigate = useNavigate();
  const [phase, setPhase] = useState("loading");
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState(null);
  const [agreed, setAgreed] = useState(false);
  const [placing, setPlacing] = useState(false);
  const placingRef = useRef(false);

  const load = useCallback(async () => {
    setPhase("loading");
    setError(null);
    setAgreed(false);
    try {
      setPreview(normalizePreview(await api.previewOrder()));
      setPhase("ready");
    } catch (failure) {
      setError(failure);
      setPhase("error");
    }
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    const timer = setTimeout(load, 0);
    return () => clearTimeout(timer);
  }, [open, load]);

  const clock = useCountdown(phase === "ready" ? preview?.expires_at_ms : 0);
  const needsAck = preview ? preview.acknowledgement_required.length > 0 : false;
  const expired = phase === "ready" && clock.expired;

  const place = async () => {
    if (placingRef.current || !preview) return;
    placingRef.current = true;
    setPlacing(true);
    try {
      const order = await placeFromReview({
        confirmation_id: preview.confirmation_id,
        acknowledged_warnings: needsAck && agreed ? preview.acknowledgement_required : [],
      });
      toast("Pay now to place your order.", { tone: "success", title: "Waiting for payment" });
      onClose();
      navigate(`/app/payments?order=${order.id}`);
    } catch (failure) {
      setError(failure);
      setPhase("error");
      refreshCart();
    } finally {
      placingRef.current = false;
      setPlacing(false);
    }
  };

  const retryable = error && ["CONFIRMATION_EXPIRED", "CART_CHANGED", "CONFIRMATION_NOT_FOUND"].includes(error.code);
  const notes = preview ? preview.warnings.filter((w) => preview.acknowledgement_required.includes(w.code)) : [];

  return (
    <Dialog open={open} onClose={onClose} title="Review your order" labelledBy="checkout-title">
      {phase === "loading" ? (
        <div className="stack" aria-busy="true">
          <div className="skeleton" style={{ height: 22, width: "60%" }} />
          <div className="skeleton" style={{ height: 90 }} />
          <div className="skeleton" style={{ height: 44 }} />
        </div>
      ) : null}

      {phase === "error" ? (
        <>
          <div className="form-error" role="alert">
            <Icon name="alert" size={18} />
            <div>
              <b>{retryable ? "This preview is out of date" : "Genie can't place this order"}</b>
              <p>{error?.message}</p>
            </div>
          </div>
          <div className="dialog-actions">
            <button type="button" className="btn btn-quiet" onClick={onClose}>
              Close
            </button>
            {retryable ? (
              <button type="button" className="btn" onClick={load}>
                Get a fresh preview
              </button>
            ) : null}
          </div>
        </>
      ) : null}

      {phase === "ready" && preview ? (
        <>
          <p className="stamp">
            <Icon name="shield" size={16} />
            Verified preview
          </p>
          <p>
            From <b>{preview.restaurant?.name}</b>, delivering to {preview.address}.
          </p>
          <ul className="review-lines">
            {preview.items.map((item) => (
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
            <b>{inr(preview.total)}</b>
          </div>
          <p className="muted">
            Arrives in about {minutes(preview.eta_minutes)}, {plural(preview.items.reduce((n, i) => n + i.quantity, 0), "item")}.{" "}
            <span className={clock.seconds < 60 ? "urgent" : ""}>
              {expired ? "This preview expired." : `Expires in ${countdown(clock.seconds)}${clock.seconds < 60 ? ". Confirm soon." : "."}`}
            </span>
          </p>
          {notes.length ? (
            <div className="notice notice-warn">
              <Icon name="alert" size={18} />
              <div>
                {notes.map((w) => (
                  <p key={w.code}>{w.message}</p>
                ))}
                <label className="switch ack-check">
                  <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
                  <span>Yes, I still want to place this order</span>
                </label>
              </div>
            </div>
          ) : null}
          <div className="dialog-actions">
            <button type="button" className="btn btn-quiet" onClick={onClose}>
              Not yet
            </button>
            {expired ? (
              <button type="button" className="btn" onClick={load}>
                Get a fresh preview
              </button>
            ) : (
              <button type="button" className="btn" onClick={place} disabled={placing || (needsAck && !agreed)}>
                {placing ? <span className="spinner" aria-hidden="true" /> : null}
                Place order, {inr(preview.total)}
              </button>
            )}
          </div>
        </>
      ) : null}
    </Dialog>
  );
}
