import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "motion/react";
import { Link, useSearchParams } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import PaySuccess from "../../components/shop/PaySuccess.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import usePayments from "../../hooks/usePayments.js";
import { inr, shortId } from "../../lib/money.js";
import { METHODS, methodLabel, qrCells } from "../../lib/payments.js";
import { useShop } from "../../state/ShopContext.jsx";

const STEPS = ["Contacting your bank", "Confirming the amount", "Almost done"];
const WALLET_BALANCE = 5000;

function Qr({ seed }) {
  const cells = qrCells(seed);
  return (
    <svg className="pay-qr" viewBox="0 0 21 21" role="img" aria-label="Demo QR code, not scannable" shapeRendering="crispEdges">
      <rect width="21" height="21" fill="#fff" />
      {cells.map(([x, y]) => (
        <rect key={`${x}-${y}`} x={x} y={y} width="1" height="1" fill="#111827" />
      ))}
    </svg>
  );
}

function MethodPanel({ method, order }) {
  if (method === "upi") {
    return (
      <div className="pay-panel pay-upi">
        <Qr seed={order.id} />
        <div>
          <b>Scan with any UPI app</b>
          <p className="muted">This code is a drawing. It cannot be scanned.</p>
          <p className="pay-chip mono">demo@twiggy</p>
        </div>
      </div>
    );
  }
  if (method === "card") {
    return (
      <div className="pay-panel pay-card-wrap">
        <div className="demo-card" aria-label="Demo card">
          <span className="demo-card-brand">Twiggy Demo</span>
          <span className="demo-card-chip" aria-hidden="true" />
          <span className="demo-card-number mono">4242 4242 4242 4242</span>
          <span className="demo-card-foot">
            <span>DEMO CARD</span>
            <span className="mono">12/30</span>
          </span>
        </div>
        <p className="muted">A pretend card. You do not type any card details here.</p>
      </div>
    );
  }
  return (
    <div className="pay-panel pay-wallet">
      <span className="pay-wallet-icon">
        <Icon name="bag" size={22} />
      </span>
      <div className="grow">
        <b>Twiggy Wallet</b>
        <p className="muted">Demo balance {inr(WALLET_BALANCE)}</p>
      </div>
      <b>{inr(Math.max(WALLET_BALANCE - order.total, 0))} left</b>
    </div>
  );
}

export default function PaymentsPage() {
  usePageTitle("Payments");
  const { orders, ordersLoaded } = useShop();
  const { paid, pay } = usePayments();
  const [params] = useSearchParams();
  const reduce = useReducedMotion();
  const [method, setMethod] = useState("upi");
  const [phase, setPhase] = useState("form");
  const [step, setStep] = useState(0);
  const [receipt, setReceipt] = useState(null);
  const timers = useRef([]);

  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const payable = orders.filter((o) => o.status !== "CANCELLED" && !paid[o.id]);
  const wanted = params.get("order");
  const target = payable.find((o) => o.id === wanted) || payable[0] || null;
  const history = orders
    .filter((o) => paid[o.id])
    .sort((a, b) => String(paid[b.id].paidAt).localeCompare(String(paid[a.id].paidAt)));
  const busy = phase === "processing";

  const start = () => {
    if (!target || busy) return;
    const order = target;
    const total = reduce ? 700 : 2400;
    setPhase("processing");
    setStep(0);
    timers.current.forEach(clearTimeout);
    timers.current = [
      setTimeout(() => setStep(1), total * 0.4),
      setTimeout(() => setStep(2), total * 0.75),
      setTimeout(() => {
        const entry = pay(order.id, method);
        setReceipt({ order, entry });
        setPhase("success");
      }, total),
    ];
  };

  const finish = () => {
    setReceipt(null);
    setPhase("form");
  };

  return (
    <div className="page stack">
      <div className="page-head">
        <div>
          <h1>Payments</h1>
          <p className="muted">Pay for an order. This is a demo, so no real money moves.</p>
        </div>
      </div>
      <p className="pay-note" role="note">
        <Icon name="info" size={18} />
        <span>
          <b>Demo only.</b> Nothing you do here is sent to a bank. The paid state stays in this browser.
        </span>
      </p>
      {!ordersLoaded ? (
        <div className="skeleton" style={{ height: 280 }} />
      ) : (
        <div className="pay-grid">
          <section className="card pay-main" aria-label="Checkout">
            {phase === "success" && receipt ? (
              <PaySuccess order={receipt.order} entry={receipt.entry} onDone={finish} />
            ) : target ? (
              <>
                <h2 className="card-title">Choose how to pay</h2>
                <div className="pay-methods" role="radiogroup" aria-label="Payment method">
                  {METHODS.map((m) => (
                    <button
                      key={m.key}
                      type="button"
                      role="radio"
                      aria-checked={method === m.key}
                      className="pay-method"
                      disabled={busy}
                      onClick={() => setMethod(m.key)}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
                <MethodPanel method={method} order={target} />
                <button type="button" className="btn btn-lg btn-block pay-go" onClick={start} disabled={busy}>
                  {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="lock" size={18} />}
                  {busy ? `Paying ${inr(target.total)}` : `Pay ${inr(target.total)} with ${methodLabel(method)}`}
                </button>
                <div className="pay-progress" aria-live="polite">
                  {busy ? (
                    <>
                      <span className="pay-bar" style={{ "--ms": `${reduce ? 700 : 2400}ms` }} />
                      <span className="muted">{STEPS[step]}</span>
                    </>
                  ) : (
                    <span className="muted">Pressing the button plays a demo payment.</span>
                  )}
                </div>
              </>
            ) : (
              <div className="empty">
                <Icon name="card" size={28} />
                <h3>Nothing to pay</h3>
                <p>{orders.length ? "Every order is paid or cancelled." : "Place an order with Genie and it shows up here."}</p>
                <Link to="/app" className="btn">
                  Ask Genie
                </Link>
              </div>
            )}
          </section>
          <div className="stack">
            {target && phase !== "success" ? (
              <section className="card" aria-label="Order summary">
                <h2 className="card-title">
                  Order summary
                  {payable.length > 1 ? <span className="pill">{payable.length} to pay</span> : null}
                </h2>
                <p className="tracker-note">
                  <b>{target.restaurant?.name}</b>
                  <span className="mono muted"> #{shortId(target.id)}</span>
                </p>
                <ul className="review-lines">
                  {target.items.map((item) => (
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
                  <b>{inr(target.total)}</b>
                </div>
              </section>
            ) : null}
            {history.length ? (
              <section className="card" aria-label="Payment history">
                <h2 className="card-title">Paid</h2>
                <ul className="pay-history">
                  {history.map((order) => (
                    <li key={order.id}>
                      <span className="grow">
                        <b>{order.restaurant?.name}</b>
                        <span className="muted">
                          {" "}
                          <span className="mono">{paid[order.id].reference}</span>, {methodLabel(paid[order.id].method)}
                        </span>
                      </span>
                      <span className="pill pill-ok">Paid</span>
                      <b>{inr(order.total)}</b>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
