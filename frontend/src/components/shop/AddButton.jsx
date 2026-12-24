import { useEffect, useRef, useState } from "react";
import { useShop } from "../../state/ShopContext.jsx";
import Icon from "../Icon.jsx";

export default function AddButton({ dish, label = false, onAdded }) {
  const { addDish, cartBusy } = useShop();
  const [phase, setPhase] = useState("idle");
  const timer = useRef(null);
  const closed = dish.is_open === false;

  useEffect(() => () => clearTimeout(timer.current), []);

  const click = async () => {
    if (phase === "busy" || cartBusy) return;
    setPhase("busy");
    const result = await addDish(dish);
    if (result.ok) {
      setPhase("done");
      onAdded?.(dish);
      timer.current = setTimeout(() => setPhase("idle"), 1400);
    } else {
      setPhase("idle");
    }
  };

  const text = closed ? "Closed" : phase === "done" ? "Added" : "Add to cart";
  const icon = phase === "busy" ? <span className="spinner" aria-hidden="true" /> : <Icon name={phase === "done" ? "check" : "plus"} size={label ? 18 : 20} strokeWidth={2.4} />;

  if (label) {
    return (
      <button type="button" className="btn btn-block add-wide" onClick={click} disabled={closed || phase === "busy"}>
        {icon}
        {text}
      </button>
    );
  }
  return (
    <button
      type="button"
      className={`add-round ${phase === "done" ? "is-done" : ""}`}
      onClick={click}
      disabled={closed || phase === "busy"}
      aria-label={closed ? `${dish.name} is unavailable, the restaurant is closed` : `Add ${dish.name} to cart`}
    >
      {icon}
    </button>
  );
}
