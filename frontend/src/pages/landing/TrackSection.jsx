import { motion } from "motion/react";
import DishImage from "../../components/DishImage.jsx";
import { STAGES } from "../../lib/orderStages.js";
import { EASE, useSequence } from "./motionKit.js";
import Reveal from "./Reveal.jsx";

const TIMES = [600, 1700, 2800, 3900, 5000];

export default function TrackSection() {
  const { ref, step } = useSequence(TIMES);
  const reached = Math.max(0, step - 1);
  return (
    <section className="ls ls-track" id="track" ref={ref} aria-labelledby="track-title">
      <div className="ls-inner track-inner">
        <Reveal as="h2" className="ls-title">
          <span id="track-title">
            Follow it from the kitchen <i className="serif">to your door</i>
          </span>
        </Reveal>
        <Reveal as="p" className="muted track-lede" delay={0.12}>
          Orders move through five stages on their own. The status you see in chat, in the app and over MCP all come from the same place.
        </Reveal>
        <div className="track">
          <div className="track-line" aria-hidden="true">
            <motion.span
              className="track-beam"
              initial={false}
              animate={{ scaleX: step === 0 ? 0 : reached / (STAGES.length - 1) }}
              transition={{ duration: 1.1, ease: EASE }}
            />
            <motion.span
              className="track-rider"
              initial={false}
              animate={{ left: `${(step === 0 ? 0 : reached / (STAGES.length - 1)) * 100}%` }}
              transition={{ duration: 1.1, ease: EASE }}
            >
              <DishImage name="Veg Thali" />
            </motion.span>
          </div>
          <ol className="track-stages">
            {STAGES.map((item, i) => (
              <li key={item.key} className={step > 0 && i < reached ? "is-done" : step > 0 && i === reached ? "is-now" : ""} aria-current={step > 0 && i === reached ? "step" : undefined}>
                <span className="track-dot" />
                <b>{item.label}</b>
                <span className="muted">{item.hint}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
