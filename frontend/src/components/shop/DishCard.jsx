import { Link } from "react-router-dom";
import { inr } from "../../lib/money.js";
import DishImage from "../DishImage.jsx";
import Icon from "../Icon.jsx";
import VegMark from "../VegMark.jsx";
import AddButton from "./AddButton.jsx";

export default function DishCard({ dish, wide = false, compact = false }) {
  const closed = dish.is_open === false;
  return (
    <article className={`dish-card ${compact ? "is-compact" : ""} ${closed ? "is-closed" : ""}`}>
      <div className="dish-pic">
        {dish.spice_level >= 1 ? (
          <span className="spice-tag">
            <Icon name="flame" size={13} />
            Spice {dish.spice_level}
          </span>
        ) : null}
        <DishImage name={dish.name} cuisine={dish.cuisine} />
      </div>
      <h3 className="dish-name">
        <VegMark type={dish.veg_type} />
        <span>{dish.name}</span>
      </h3>
      <p className="dish-sub">
        {dish.restaurant_id ? (
          <Link to={`/app/restaurant/${dish.restaurant_id}`} className="link-subtle">
            {dish.restaurant_name}
          </Link>
        ) : null}
        {dish.cuisine ? `, ${dish.cuisine}` : ""}
      </p>
      <div className="dish-foot">
        <span className="price">{inr(dish.price)}</span>
        <span className="pill">
          <Icon name="clock" size={13} />
          {dish.eta_minutes} min
        </span>
        {wide ? null : <AddButton dish={dish} />}
      </div>
      {wide ? <AddButton dish={dish} label /> : null}
      {closed ? <p className="dish-closed">Restaurant closed right now</p> : null}
    </article>
  );
}
