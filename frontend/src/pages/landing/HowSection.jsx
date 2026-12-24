import { motion } from "motion/react";
import DishImage from "../../components/DishImage.jsx";
import Icon from "../../components/Icon.jsx";
import { LogoMark } from "../../components/Logo.jsx";
import VegMark from "../../components/VegMark.jsx";
import { EASE, useSequence } from "./motionKit.js";
import Reveal from "./Reveal.jsx";

const TIMES = [500, 1300, 1900, 2500, 3100, 4000, 5600, 6600];

const STEPS = [
  ["You ask in plain words", "Say what you want, with a budget or a mood. Genie asks one question if it needs to.", 1],
  ["Genie uses tools you can see", "Every search and cart change is a visible tool call with its name and time.", 3],
  ["Nothing is ordered until you say yes", "You get a verified preview with a countdown. Only your yes places the order.", 6],
];

function Pop({ show, children, className = "" }) {
  return (
    <motion.div
      className={className}
      initial={false}
      animate={show ? { opacity: 1, y: 0, scale: 1 } : { opacity: 0, y: 14, scale: 0.97 }}
      transition={{ duration: 0.5, ease: EASE }}
      style={{ pointerEvents: "none" }}
    >
      {children}
    </motion.div>
  );
}

function Pill({ name, ms }) {
  return (
    <span className="tool-pill is-ok">
      <Icon name="check" size={14} strokeWidth={2.6} />
      <span className="mono">{name}</span>
      <span className="mono tool-ms">{ms}</span>
    </span>
  );
}

export default function HowSection() {
  const { ref, step } = useSequence(TIMES);
  return (
    <section className="ls ls-how" id="how" ref={ref} aria-labelledby="how-title">
      <div className="ls-inner how-grid">
        <div className="how-copy">
          <Reveal as="h2" className="ls-title" y={30}>
            <span id="how-title">
              Genie can search, fill your cart and show the total. <i className="serif">Only your yes can place the order.</i>
            </span>
          </Reveal>
          <ol className="how-steps">
            {STEPS.map(([title, text, at], i) => (
              <Reveal as="li" key={title} delay={0.15 + i * 0.12} className={`how-step ${step >= at ? "is-on" : ""}`}>
                <span className="how-num">{i + 1}</span>
                <span>
                  <b>{title}</b>
                  <span className="muted">{text}</span>
                </span>
              </Reveal>
            ))}
          </ol>
        </div>

        <Reveal className="phone-stage" x={40} y={0} delay={0.15}>
          <div className="phone" aria-hidden="true">
            <div className="phone-notch" />
            <div className="phone-screen">
              <header className="phone-head">
                <LogoMark size={20} />
                <b>Genie</b>
              </header>
              <div className="phone-chat">
                <Pop show={step >= 1} className="p-user">
                  Something spicy under ₹400, no peanuts
                </Pop>
                <div className="p-pills">
                  <Pop show={step >= 2}>
                    <Pill name="search_restaurants" ms="0.4s" />
                  </Pop>
                  <Pop show={step >= 3}>
                    <Pill name="get_menu" ms="0.2s" />
                  </Pop>
                  <Pop show={step >= 4}>
                    <Pill name="add_to_cart" ms="0.1s" />
                  </Pop>
                  <Pop show={step >= 5}>
                    <Pill name="preview_order" ms="0.1s" />
                  </Pop>
                </div>
                <Pop show={step >= 5} className="p-card">
                  <span className="stamp">
                    <Icon name="shield" size={12} />
                    Verified preview
                  </span>
                  <div className="p-line">
                    <span className="p-dish">
                      <DishImage name="Mysore Masala Dosa" eager />
                    </span>
                    <span className="grow">
                      <VegMark type="veg" /> 1 × Mysore Masala Dosa
                    </span>
                    <b>₹343</b>
                  </div>
                  <div className="p-total">
                    <span>Total</span>
                    <b>₹343</b>
                  </div>
                </Pop>
                <Pop show={step >= 6} className="p-user p-yes">
                  yes
                </Pop>
                <Pop show={step >= 7} className="p-done">
                  <span className="p-tick">
                    <Icon name="check" size={16} strokeWidth={2.6} />
                  </span>
                  <span>
                    <b>Order placed</b>
                    <br />
                    <span className="muted">Chaat Hub 1, ₹343</span>
                  </span>
                </Pop>
              </div>
            </div>
          </div>
          <Pop show={step >= 3} className="glass glass-a">
            <Icon name="shield" size={16} />
            <span>No peanut, veg only, ₹500</span>
          </Pop>
          <Pop show={step >= 5} className="glass glass-b">
            <Icon name="cart" size={16} />
            <span>
              Cart <b>₹343</b>, under budget
            </span>
          </Pop>
        </Reveal>
      </div>
    </section>
  );
}
