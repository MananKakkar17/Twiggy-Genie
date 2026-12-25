import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import AssistantTurn from "../../components/chat/AssistantTurn.jsx";
import Composer from "../../components/chat/Composer.jsx";
import VoiceButtons, { VoiceNotes } from "../../components/chat/VoiceButtons.jsx";
import useVoiceInput from "../../hooks/useVoiceInput.js";
import DishImage from "../../components/DishImage.jsx";
import Icon from "../../components/Icon.jsx";
import Workspace from "../../components/shell/Workspace.jsx";
import DishCard from "../../components/shop/DishCard.jsx";
import RightNow from "../../components/shop/RightNow.jsx";
import useSuggestions from "../../hooks/useSuggestions.js";
import usePageTitle from "../../hooks/usePageTitle.js";
import { api } from "../../lib/api.js";
import { useAuth } from "../../state/AuthContext.jsx";
import { useChat } from "../../state/ChatContext.jsx";
import { useShop } from "../../state/ShopContext.jsx";

const STARTERS = ["Spicy under ₹300", "Light veg lunch", "Something sweet", "Dinner for two under ₹600"];

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  if (hour < 22) return "Good evening";
  return "Late night craving";
}

function GuardrailPeek() {
  const [events, setEvents] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    api
      .guardrailEvents(controller.signal)
      .then((out) => setEvents(out.events.slice(0, 3)))
      .catch(() => setEvents([]));
    return () => controller.abort();
  }, []);
  return (
    <section className="card" aria-labelledby="peek-title">
      <h2 className="card-title" id="peek-title">
        Guardrail activity
        <Link to="/app/guardrails" className="btn-link">
          View all
        </Link>
      </h2>
      {events === null ? (
        <div className="skeleton" style={{ height: 70 }} />
      ) : events.length === 0 ? (
        <p className="muted">Nothing has been blocked yet. When Genie or another client tries something unsafe, it shows up here.</p>
      ) : (
        <ul className="peek-list">
          {events.map((event) => (
            <li key={event.id} className="peek-item">
              <b className="mono">{event.code}</b>
              <p className="muted">{event.message}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Popular() {
  const [dishes, setDishes] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    api
      .restaurants({ sort: "rating", limit: 6, dish_limit: 1, open_only: true }, controller.signal)
      .then((out) =>
        setDishes(
          out.results
            .filter((r) => r.matching_dishes.length)
            .slice(0, 2)
            .map((r) => ({ ...r.matching_dishes[0], restaurant_name: r.name, cuisine: r.cuisine, is_open: r.is_open })),
        ),
      )
      .catch(() => setDishes([]));
    return () => controller.abort();
  }, []);
  if (dishes === null)
    return (
      <>
        <div className="skeleton" style={{ height: 250 }} />
        <div className="skeleton" style={{ height: 250 }} />
      </>
    );
  return dishes.map((dish) => <DishCard key={dish.id} dish={dish} />);
}

function Home() {
  const chat = useChat();
  const { user } = useAuth();
  const [text, setText] = useState("");
  const voiceInput = useVoiceInput(text, setText, undefined, (spoken) => {
    if (chat.running) return;
    setText("");
    chat.send(spoken);
  });
  const suggestions = useSuggestions();
  const submit = (event) => {
    event.preventDefault();
    voiceInput.voice.stop();
    if (text.trim()) chat.send(text);
  };
  return (
    <div className="stack home">
      <section className="hero" aria-labelledby="hero-title">
        <div className="hero-copy">
          <p className="hero-greet">
            {suggestions?.greeting || greeting()}
            {user.is_eval ? "" : `, ${user.name.split(" ")[0]}`}
          </p>
          <h1 id="hero-title">
            Hungry? Just <i className="serif">tell Genie</i>
          </h1>
          <p>Say what you want. Genie checks your diet, allergens and budget, shows the cart, and asks before ordering.</p>
          <form className="ask" onSubmit={submit}>
            <label htmlFor="home-ask" className="sr-only">
              Tell Genie what you want
            </label>
            <input id="home-ask" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask Genie to order..." maxLength={2000} autoComplete="off" />
            <VoiceButtons input={voiceInput} />
            <button type="submit" disabled={!text.trim() || chat.running}>
              Ask
            </button>
          </form>
          <VoiceNotes input={voiceInput} />
          <ul className="chips">
            {STARTERS.map((s) => (
              <li key={s}>
                <button type="button" className="chip chip-on-hero" onClick={() => chat.send(s)} disabled={chat.running}>
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="hero-art" aria-hidden="true">
          <DishImage name="Veg Dum Biryani" className="hero-art-main" eager />
          <DishImage name="Masala Dosa" className="hero-art-a" eager />
          <DishImage name="Gulab Jamun" className="hero-art-b" eager />
          <DishImage name="Veg Thali" className="hero-art-c" eager />
        </div>
      </section>
      <RightNow data={suggestions} />
      <div className="home-cards">
        <Popular />
        <section className="tile">
          <h2>Use Twiggy in your own assistant</h2>
          <p>Connect Claude, ChatGPT or Gemini with one token. They get the same tools and the same safety rules.</p>
          <Link to="/app/connect" className="btn btn-ghost">
            Connect
          </Link>
        </section>
      </div>
      <GuardrailPeek />
    </div>
  );
}

function suggestionsFor(cart, running) {
  if (running) return [];
  if (cart.items.length) return ["Make it two", "Swap for less spicy", "Show my cart"];
  return ["Show my cart", "Where is my order?"];
}

function ChatView() {
  const chat = useChat();
  const { cart } = useShop();
  const { state } = chat;
  const listRef = useRef(null);
  const pinned = useRef(true);
  const [away, setAway] = useState(false);

  const onScroll = () => {
    const node = listRef.current;
    if (!node) return;
    const near = node.scrollHeight - node.scrollTop - node.clientHeight < 140;
    pinned.current = near;
    setAway(!near);
  };

  useLayoutEffect(() => {
    const node = listRef.current;
    if (node && pinned.current) node.scrollTop = node.scrollHeight;
  }, [state.turns, state.status]);

  const jump = () => {
    const node = listRef.current;
    if (node) node.scrollTo({ top: node.scrollHeight, behavior: "smooth" });
  };

  return (
    <div className="chat">
      <div className="chat-bar">
        <h1 className="chat-title">Chat with Genie</h1>
        <button type="button" className="btn btn-sm btn-quiet" onClick={chat.newChat} disabled={chat.running}>
          <Icon name="plus" size={15} />
          New chat
        </button>
      </div>
      <div className="chat-list" ref={listRef} onScroll={onScroll} aria-label="Conversation" role="log" aria-live="polite" aria-relevant="additions">
        {state.turns.map((turn) =>
          turn.role === "user" ? (
            <div key={turn.id} className="msg msg-user">
              <div className="bubble bubble-user">{turn.text}</div>
            </div>
          ) : (
            <AssistantTurn key={turn.id} turn={turn} status={state.status} />
          ),
        )}
      </div>
      {away ? (
        <button type="button" className="btn btn-sm jump" onClick={jump}>
          <Icon name="chevron" size={14} />
          Latest
        </button>
      ) : null}
      <Composer suggestions={suggestionsFor(cart, chat.running)} />
    </div>
  );
}

export default function GeniePage() {
  usePageTitle("Genie");
  const chat = useChat();
  return <Workspace>{chat.state.turns.length ? <ChatView /> : <Home />}</Workspace>;
}
