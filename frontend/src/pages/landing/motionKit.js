import { useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";

export const EASE = [0.22, 1, 0.36, 1];

export function useSequence(times, amount = 0.45) {
  const reduce = useReducedMotion();
  const ref = useRef(null);
  const seen = useInView(ref, { once: true, amount });
  const [step, setStep] = useState(0);
  const last = times.length;

  useEffect(() => {
    if (!seen) return undefined;
    if (reduce) {
      const id = setTimeout(() => setStep(last), 0);
      return () => clearTimeout(id);
    }
    const ids = times.map((ms, i) => setTimeout(() => setStep(i + 1), ms));
    return () => ids.forEach(clearTimeout);
  }, [seen, reduce, last, times]);

  return { ref, step, seen };
}
