import { motion, useReducedMotion } from "motion/react";
import { EASE } from "./motionKit.js";

export default function Reveal({ children, delay = 0, y = 28, x = 0, className = "", as = "div", amount = 0.3 }) {
  const reduce = useReducedMotion();
  const Tag = motion[as];
  return (
    <Tag
      className={className}
      initial={reduce ? false : { opacity: 0, y, x }}
      whileInView={{ opacity: 1, y: 0, x: 0 }}
      viewport={{ once: true, amount }}
      transition={{ duration: 0.75, delay, ease: EASE }}
    >
      {children}
    </Tag>
  );
}
