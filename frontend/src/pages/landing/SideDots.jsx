import { useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

const DOTS = [
  ["top", "Home"],
  ["how", "How it works"],
  ["safety", "Safety"],
  ["track", "Tracking"],
  ["personas", "Personas"],
  ["connect", "Connect"],
];

export default function SideDots() {
  const reduce = useReducedMotion();
  const [active, setActive] = useState("top");

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActive(entry.target.id);
        });
      },
      { threshold: 0.55 },
    );
    DOTS.forEach(([id]) => {
      const node = document.getElementById(id);
      if (node) observer.observe(node);
    });
    return () => observer.disconnect();
  }, []);

  const go = (id) => document.getElementById(id)?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });

  return (
    <nav className="sidedots" aria-label="Sections">
      <ul>
        {DOTS.map(([id, label]) => (
          <li key={id}>
            <button type="button" className={active === id ? "is-on" : ""} onClick={() => go(id)} aria-label={label} aria-current={active === id ? "true" : undefined}>
              <span className="sidedots-tip">{label}</span>
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}
