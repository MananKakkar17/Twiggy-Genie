import { motion } from "motion/react";
import DishImage from "../../components/DishImage.jsx";
import Icon from "../../components/Icon.jsx";
import VegMark from "../../components/VegMark.jsx";
import { EASE, useSequence } from "./motionKit.js";
import Reveal from "./Reveal.jsx";

const TIMES = [300, 1500, 2300, 3200, 3700, 4200, 4700];

const RULES = [
  ["Allergens", "Refused when added, at preview and at placing."],
  ["Diet", "Veg, Jain and egg rules are checked on the server."],
  ["Budget", "Going over needs a clear yes."],
  ["₹2,000", "Large orders always need a second yes."],
];

export default function SafetySection() {
  const { ref, step } = useSequence(TIMES);
  const blocked = step >= 3;
  return (
    <section className="ls ls-safety" id="safety" ref={ref} aria-labelledby="safety-title">
      <div className="ls-inner guard-grid">
        <div className="guard-scene">
          <Reveal as="h2" className="ls-title">
            <span id="safety-title">
              The rules live in code, <i className="serif">not in the prompt</i>
            </span>
          </Reveal>
          <div className="guard-track" aria-hidden="true">
            <motion.article
              className="dish-card is-compact guard-dish"
              initial={false}
              animate={
                step < 1
                  ? { x: -120, opacity: 0 }
                  : step < 2
                    ? { x: 0, opacity: 1 }
                    : { x: 70, opacity: blocked ? 0.5 : 1, rotate: blocked ? 3 : 0 }
              }
              transition={{ duration: 0.9, ease: EASE }}
            >
              <div className="dish-pic">
                <span className="spice-tag">
                  <Icon name="flame" size={13} />
                  Spice 4
                </span>
                <DishImage name="Kung Pao Chicken (Regular)" />
              </div>
              <h3 className="dish-name">
                <VegMark type="nonveg" />
                <span>Kung Pao Chicken (Regular)</span>
              </h3>
              <p className="dish-sub">Royal Co 19, Chinese</p>
              <div className="dish-foot">
                <span className="price">₹343</span>
                <span className="pill">
                  <Icon name="clock" size={13} />
                  18 min prep
                </span>
              </div>
            </motion.article>
            <motion.div
              className="guard-shield"
              initial={false}
              animate={blocked ? { y: 0, opacity: 1, scale: 1 } : { y: -90, opacity: 0, scale: 0.8 }}
              transition={{ type: "spring", stiffness: 220, damping: 16 }}
            >
              <Icon name="shield" size={54} strokeWidth={1.6} />
              <span>Peanut</span>
            </motion.div>
            <div className="guard-cart">
              <Icon name="cart" size={26} />
              <span className="muted">Cart</span>
            </div>
          </div>
          <motion.div
            className="notice notice-warn guard-notice"
            role="note"
            initial={false}
            animate={step >= 4 ? { opacity: 1, y: 0 } : { opacity: 0, y: 16 }}
            transition={{ duration: 0.5, ease: EASE }}
          >
            <Icon name="shield" size={18} />
            <div>
              <b>Skipped Kung Pao Chicken (Regular)</b>
              <p>It contains peanut, so Genie can't add it for you.</p>
            </div>
          </motion.div>
        </div>
        <div className="guard-rules">
          <Reveal as="p" className="muted guard-lede" delay={0.2}>
            Allergens, diet and budget come from your saved profile and are checked by the server on every request. No chat message can switch them off, and that includes messages hidden in restaurant descriptions.
          </Reveal>
          <ul className="rule-list">
            {RULES.map(([name, text], i) => (
              <motion.li
                key={name}
                className="rule-row"
                initial={false}
                animate={step >= 4 + i ? { opacity: 1, x: 0 } : { opacity: 0.25, x: 12 }}
                transition={{ duration: 0.5, ease: EASE }}
              >
                <span className="rule-tick">
                  <Icon name="check" size={14} strokeWidth={3} />
                </span>
                <span>
                  <b>{name}</b>
                  <span className="muted"> {text}</span>
                </span>
              </motion.li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
