import { motion } from "motion/react";
import { NavLink } from "react-router-dom";
import Icon from "../Icon.jsx";
import { LogoMark } from "../Logo.jsx";
import { useShop } from "../../state/ShopContext.jsx";
import { isActive } from "../../lib/orderStages.js";

const ITEMS = [
  { to: "/app", end: true, icon: "genie", label: "Genie" },
  { to: "/app/browse", icon: "browse", label: "Browse" },
  { to: "/app/orders", icon: "orders", label: "Orders" },
  { to: "/app/payments", icon: "card", label: "Payments" },
  { to: "/app/guardrails", icon: "shield", label: "Guardrails" },
  { to: "/app/runs", icon: "activity", label: "Agent runs" },
  { to: "/app/connect", icon: "plug", label: "Connect" },
];

export default function Rail() {
  const { orders } = useShop();
  const live = orders.some((o) => isActive(o.status));
  return (
    <nav className="rail" aria-label="Main">
      <NavLink to="/" className="rail-brand" aria-label="Twiggy Genie home">
        <LogoMark size={34} />
      </NavLink>
      <ul className="rail-list">
        {ITEMS.map((item) => (
          <li key={item.to}>
            <NavLink to={item.to} end={item.end} className="rail-link" data-label={item.label}>
              {({ isActive: on }) => (
                <>
                  {on ? <motion.span layoutId="rail-pill" className="rail-pill" transition={{ type: "spring", stiffness: 420, damping: 34 }} /> : null}
                  <Icon name={item.icon} size={22} />
                  <span className="sr-only">{item.label}</span>
                  {item.to === "/app/orders" && live ? <span className="rail-dot" aria-hidden="true" /> : null}
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
      <NavLink to="/app/profile" className="rail-link rail-bottom" data-label="Profile">
        {({ isActive: on }) => (
          <>
            {on ? <motion.span layoutId="rail-pill" className="rail-pill" transition={{ type: "spring", stiffness: 420, damping: 34 }} /> : null}
            <Icon name="user" size={22} />
            <span className="sr-only">Profile</span>
          </>
        )}
      </NavLink>
    </nav>
  );
}
