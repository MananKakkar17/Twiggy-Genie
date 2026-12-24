import { useState } from "react";
import { countdown, inr, minutes, plural } from "../../lib/money.js";
import { findOpenPreview } from "../../lib/chatReducer.js";
import { cartSignature } from "../../lib/normalize.js";
import useCountdown from "../../hooks/useCountdown.js";
import { useAuth } from "../../state/AuthContext.jsx";
import { useChat } from "../../state/ChatContext.jsx";
import { useShop } from "../../state/ShopContext.jsx";
import DishImage from "../DishImage.jsx";
import Icon from "../Icon.jsx";
import CheckoutDialog from "./CheckoutDialog.jsx";

const HIGH_VALUE_LIMIT = 2000;

function budgetNote(total, budget) {
  if (!budget) return "";
  if (total > budget) return `${inr(total)} is ${inr(total - budget)} over your ${inr(budget)} budget. Genie will ask before ordering.`;
  if (total > HIGH_VALUE_LIMIT) return "Orders above ₹2,000 need a second yes.";
  return `${inr(total)} of your ${inr(budget)} budget.`;
}

export default function CartPanel() {
  const { user } = useAuth();
  const { cart, cartBusy, setQuantity, clearCart } = useShop();
  const chat = useChat();
  const [reviewing, setReviewing] = useState(false);
  const open = findOpenPreview(chat.state);
  const clock = useCountdown(open?.preview.expires_at_ms);

  const budget = cart.budget || user.profile.budget;
  const over = cart.total > budget;
  const share = budget ? Math.min(cart.total / budget, 1) : 0;
  const empty = cart.items.length === 0;
  const lineQuantity = cart.items.reduce((n, i) => n + i.quantity, 0);
  const previewLive = open && !clock.expired && cartSignature(cart.items) === cartSignature(open.preview.items);

  return (
    <section className="card cart" aria-label="Your cart">
      <h2 className="card-title">
        Your cart
        {previewLive ? (
          <span className="stamp">
            <Icon name="shield" size={14} />
            Verified preview
          </span>
        ) : null}
        {empty ? null : (
          <button type="button" className="btn-link" onClick={clearCart} disabled={cartBusy}>
            Clear
          </button>
        )}
      </h2>

      {empty ? (
        <div className="empty cart-empty">
          <Icon name="cart" size={28} />
          <h3>Your cart is empty</h3>
          <p>Ask Genie for something, or add a dish from Browse.</p>
        </div>
      ) : (
        <>
          <p className="muted cart-from">
            From <b>{cart.restaurant?.name}</b>
          </p>
          <ul className="cart-lines">
            {cart.items.map((item) => (
              <li key={item.dish_id} className="cart-line">
                <span className="cart-thumb">
                  <DishImage name={item.name} />
                </span>
                <div className="grow">
                  <b className="cart-name">{item.name}</b>
                  <span className="muted">{inr(item.unit_price)} each</span>
                </div>
                <div className="stepper" role="group" aria-label={`Quantity of ${item.name}`}>
                  <button type="button" onClick={() => setQuantity(item.dish_id, item.quantity - 1)} disabled={cartBusy} aria-label={`One less ${item.name}`}>
                    <Icon name={item.quantity === 1 ? "trash" : "minus"} size={14} strokeWidth={2.2} />
                  </button>
                  <output aria-live="polite">{item.quantity}</output>
                  <button type="button" onClick={() => setQuantity(item.dish_id, item.quantity + 1)} disabled={cartBusy} aria-label={`One more ${item.name}`}>
                    <Icon name="plus" size={14} strokeWidth={2.2} />
                  </button>
                </div>
                <b className="cart-line-total">{inr(item.line_total)}</b>
              </li>
            ))}
          </ul>

          <div className="budget" aria-hidden="true">
            <span className={over ? "is-over" : ""} style={{ transform: `scaleX(${share})` }} />
          </div>
          <p className={`budget-note ${over ? "is-over" : ""}`}>{budgetNote(cart.total, budget)}</p>

          {cart.issues.map((issue) => (
            <p key={`${issue.code}-${issue.dish_id}`} className="notice notice-danger">
              <Icon name="alert" size={16} />
              {issue.message}
            </p>
          ))}

          <div className="cart-total">
            <span>Total</span>
            <b className="rolling">{inr(cart.total)}</b>
          </div>
          {cart.eta_minutes ? (
            <p className="muted cart-eta">
              Arrives in about {minutes(cart.eta_minutes)}, {plural(lineQuantity, "item")}.
            </p>
          ) : null}

          {previewLive ? (
            <>
              <p className={`muted cart-eta ${clock.seconds < 60 ? "urgent" : ""}`}>
                Waiting for your yes. Expires in {countdown(clock.seconds)}
                {clock.seconds < 60 ? ". Confirm soon." : "."}
              </p>
              <button type="button" className="btn btn-block btn-lg" onClick={chat.confirm} disabled={chat.running}>
                {open.ackAsked ? "Yes, place it anyway" : "Confirm and place order"}
              </button>
            </>
          ) : (
            <button type="button" className="btn btn-block btn-lg" onClick={() => setReviewing(true)} disabled={cartBusy || chat.running || !cart.can_checkout}>
              Review order
            </button>
          )}
          {!cart.can_checkout && cart.issues.length ? <p className="muted cart-eta">Fix the problem above to check out.</p> : null}
        </>
      )}
      <CheckoutDialog
        open={reviewing}
        onClose={() => {
          setReviewing(false);
          chat.invalidatePreview();
        }}
      />
    </section>
  );
}
