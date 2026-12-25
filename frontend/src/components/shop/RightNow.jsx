import { inr } from "../../lib/money.js";
import { useChat } from "../../state/ChatContext.jsx";
import DishImage from "../DishImage.jsx";

export default function RightNow({ data }) {
  const chat = useChat();
  if (data === null) return <div className="skeleton" style={{ height: 210 }} />;
  if (!data.items.length) return null;
  const context = [data.daypart, data.weather].filter(Boolean).join(", ");
  return (
    <section className="rightnow" aria-labelledby="rightnow-title">
      <div className="rightnow-head">
        <h2 id="rightnow-title">Right now in {data.city}</h2>
        <p className="muted">
          {context}: {data.reason}
        </p>
      </div>
      <ul className="rightnow-list">
        {data.items.map((item) => (
          <li key={item.dish_id}>
            <button
              type="button"
              className="rightnow-card"
              disabled={chat.running}
              onClick={() => chat.send(`Order ${item.name} from ${item.restaurant_name}`)}
            >
              <DishImage name={item.name} className="rightnow-img" />
              <span className="rightnow-name">{item.name}</span>
              <span className="rightnow-meta">
                {inr(item.price)} from {item.restaurant_name}
              </span>
              <span className="rightnow-cta">Ask Genie to order</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
