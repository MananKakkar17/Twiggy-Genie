import { countdown, inr, minutes } from "../../lib/money.js";
import useCountdown from "../../hooks/useCountdown.js";
import { cartSignature } from "../../lib/normalize.js";
import { useShop } from "../../state/ShopContext.jsx";
import { useChat } from "../../state/ChatContext.jsx";
import Icon from "../Icon.jsx";

const CLOSED_WORDS = {
  placed: "Sent to payment",
  replaced: "Replaced by a newer preview",
  stale: "Your cart changed after this preview. Ask Genie for a fresh one.",
  closed: "This preview is closed. Ask Genie for a fresh one.",
};

export default function PreviewBlock({ block }) {
  const chat = useChat();
  const { preview, state, ackAsked } = block;
  const { cart } = useShop();
  const open = state === "open";
  const clock = useCountdown(open ? preview.expires_at_ms : 0);
  const expired = open && clock.expired;
  const changed = open && cartSignature(cart.items) !== cartSignature(preview.items);
  const live = open && !expired && !changed;
  const needsAck = preview.acknowledgement_required.length > 0;

  return (
    <article className={`preview-card ${live ? "" : "is-off"}`} aria-label="Order preview">
      <header className="preview-head">
        <span className="stamp">
          <Icon name="shield" size={14} />
          Verified preview
        </span>
        <span className="muted">{preview.restaurant?.name}</span>
      </header>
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
        <span>
          Total <span className="muted">· about {minutes(preview.eta_minutes)}</span>
        </span>
        <b>{inr(preview.total)}</b>
      </div>
      {preview.warnings.map((w) => (
        <p key={w.code} className="notice notice-warn">
          <Icon name="alert" size={16} />
          {w.message}
        </p>
      ))}
      {live ? (
        <>
          <p className={`muted ${clock.seconds < 60 ? "urgent" : ""}`}>
            Waiting for your yes. Expires in {countdown(clock.seconds)}
            {clock.seconds < 60 ? ". Confirm soon." : "."}
          </p>
          <div className="preview-actions">
            <button type="button" className="btn" onClick={chat.confirm} disabled={chat.running}>
              {ackAsked ? "Yes, place it anyway" : needsAck ? "Yes, place order" : "Yes, place order"}
            </button>
            <button type="button" className="btn btn-quiet" onClick={() => document.getElementById("composer-input")?.focus()}>
              Change something
            </button>
          </div>
        </>
      ) : (
        <p className="muted preview-off">
          {changed ? CLOSED_WORDS.stale : expired ? "This preview expired. Ask Genie for a fresh one." : CLOSED_WORDS[state]}
        </p>
      )}
    </article>
  );
}
