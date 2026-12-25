import { shortId } from "../../lib/money.js";
import { useShop } from "../../state/ShopContext.jsx";
import Icon from "../Icon.jsx";
import { LogoMark } from "../Logo.jsx";
import OrderTracker from "../shop/OrderTracker.jsx";

function clock(at) {
  const date = new Date(at);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
}

export default function TrackingTurn({ turn }) {
  const { orders } = useShop();
  const order = orders.find((o) => o.id === turn.orderId);
  const latest = turn.blocks[turn.blocks.length - 1];
  return (
    <div className="msg msg-assistant">
      <span className="avatar" aria-hidden="true">
        <LogoMark size={20} />
      </span>
      <div className="msg-body">
        <ul className="push-lines" aria-label={`Updates for order ${shortId(turn.orderId)}`} aria-live="polite">
          {turn.blocks.map((line, i) => (
            <li key={`${line.status}-${i}`} className={`push-line ${line.status === "CANCELLED" ? "is-bad" : ""} ${line === latest ? "is-latest" : ""}`}>
              <span className="push-icon">
                <Icon name={line.status === "CANCELLED" ? "x" : "check"} size={16} strokeWidth={2.6} />
              </span>
              <span className="grow">
                <b>{line.label}.</b> {line.text}
              </span>
              <span className="mono muted">{clock(line.at)}</span>
            </li>
          ))}
        </ul>
        {order ? <OrderTracker order={order} compact /> : null}
      </div>
    </div>
  );
}
