export default function VegMark({ type }) {
  const kind = type === "nonveg" ? "nonveg" : type === "egg" ? "egg" : "";
  const label = kind === "nonveg" ? "Non-veg" : kind === "egg" ? "Contains egg" : "Vegetarian";
  return <span className={`veg-mark ${kind}`} role="img" aria-label={label} title={label} />;
}
