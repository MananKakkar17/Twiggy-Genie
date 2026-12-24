import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DishImage from "../../components/DishImage.jsx";
import Icon from "../../components/Icon.jsx";
import VegMark from "../../components/VegMark.jsx";
import { LANDING_DISHES } from "../../lib/landingDishes.js";
import { inr } from "../../lib/money.js";
import { EASE } from "./motionKit.js";

const N = LANDING_DISHES.length;
const STEP_MS = 4200;
const VISIBLE = 4;

const at = (index) => LANDING_DISHES[((index % N) + N) % N];

export default function HeroStage() {
  const reduce = useReducedMotion();
  const [index, setIndex] = useState(0);
  const [held, setHeld] = useState(false);
  const [dir, setDir] = useState(1);

  const go = useCallback((to) => {
    setIndex((current) => {
      setDir(to >= current ? 1 : -1);
      return to;
    });
  }, []);

  useEffect(() => {
    if (held) return undefined;
    const timer = setInterval(() => {
      setDir(1);
      setIndex((current) => current + 1);
    }, STEP_MS);
    return () => clearInterval(timer);
  }, [held]);

  const dish = at(index);
  const next = at(index + 1);
  const prev = at(index - 1);
  const thumbs = Array.from({ length: VISIBLE }, (_, i) => ({ dish: at(index + i), slot: index + i }));
  const swap = reduce ? { duration: 0.2 } : { duration: 0.7, ease: EASE };

  return (
    <section
      className="hs"
      id="top"
      aria-labelledby="hs-title"
      onMouseEnter={() => setHeld(true)}
      onMouseLeave={() => setHeld(false)}
      onFocus={() => setHeld(true)}
      onBlur={() => setHeld(false)}
      onKeyDown={(event) => {
        if (event.key === "ArrowRight") go(index + 1);
        if (event.key === "ArrowLeft") go(index - 1);
      }}
    >
      <div className="hs-copy">
        <motion.h1 id="hs-title" initial={reduce ? false : { opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, ease: EASE }}>
          <b>Order food by</b> <span className="serif hs-light">just asking</span>
        </motion.h1>
        <motion.p className="lead" initial={reduce ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, delay: 0.12, ease: EASE }}>
          Tell Genie what you feel like. It checks your diet, allergens and budget, shows your cart, and orders only after you say yes.
        </motion.p>
        <motion.div className="hs-ask" initial={reduce ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, delay: 0.22, ease: EASE }}>
          <Icon name="genie" size={18} />
          <span>Something spicy under ₹300, no peanuts. I'm vegetarian.</span>
        </motion.div>
        <motion.div className="hs-cta" initial={reduce ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, delay: 0.32, ease: EASE }}>
          <Link to="/signup" className="btn-navy">
            <span className="btn-navy-dot">
              <Icon name="bag" size={18} />
            </span>
            Try Genie
          </Link>
          <a href="#connect" className="btn btn-ghost btn-lg">
            Connect your assistant
          </a>
        </motion.div>
        <motion.div className="hs-rail" initial={reduce ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, delay: 0.42, ease: EASE }}>
          <button type="button" className="hs-arrow" onClick={() => go(index - 1)} aria-label="Previous dish">
            <Icon name="chevron" size={18} className="rot-left" />
          </button>
          <ul className="hs-thumbs" aria-label="Pick a dish">
            <AnimatePresence initial={false} mode="popLayout">
              {thumbs.map(({ dish: item, slot }, i) => (
                <motion.li
                  key={slot}
                  layout
                  initial={{ opacity: 0, x: 40 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -40 }}
                  transition={{ duration: reduce ? 0.15 : 0.55, ease: EASE }}
                >
                  <button type="button" className={`hs-thumb ${i === 0 ? "is-on" : ""}`} onClick={() => go(slot)} aria-label={`Show ${item.name}, ${inr(item.price)}`} aria-current={i === 0 ? "true" : undefined}>
                    <DishImage name={item.name} cuisine={item.cuisine} eager />
                    <b>{item.name}</b>
                    <span>{inr(item.price)}</span>
                  </button>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
          <button type="button" className="hs-arrow" onClick={() => go(index + 1)} aria-label="Next dish">
            <Icon name="chevron" size={18} className="rot-right" />
          </button>
        </motion.div>
      </div>

      <div className="hs-stage" aria-live="polite">
        <div className="hs-disc" aria-hidden="true" />
        <div className="hs-peek hs-peek-a" aria-hidden="true">
          <DishImage name={prev.name} cuisine={prev.cuisine} />
        </div>
        <div className="hs-peek hs-peek-b" aria-hidden="true">
          <DishImage name={next.name} cuisine={next.cuisine} />
        </div>
        <AnimatePresence mode="popLayout" initial={false} custom={dir}>
          <motion.div
            key={dish.id}
            className="hs-main"
            custom={dir}
            initial={reduce ? { opacity: 0 } : { opacity: 0, scale: 0.86, rotate: dir * 10, x: dir * 60 }}
            animate={{ opacity: 1, scale: 1, rotate: 0, x: 0 }}
            exit={reduce ? { opacity: 0 } : { opacity: 0, scale: 1.04, rotate: dir * -8, x: dir * -60 }}
            transition={swap}
          >
            <div className="hs-photo">
              <DishImage name={dish.name} cuisine={dish.cuisine} eager />
            </div>
            <div className="hs-card">
              <p className="hs-card-name">
                <VegMark type="veg" />
                {dish.name}
              </p>
              <p className="hs-card-meta">
                <span className="hs-star">
                  <Icon name="star" size={14} />
                  {dish.rating.toFixed(1)}
                </span>
                <span>{dish.restaurant}</span>
              </p>
              <p className="hs-card-foot">
                <b>{inr(dish.price)}</b>
                <span className="hs-chip">
                  <Icon name="clock" size={14} />
                  {dish.prep} min prep
                </span>
              </p>
            </div>
          </motion.div>
        </AnimatePresence>
      </div>
    </section>
  );
}
