import { useCallback, useEffect, useState } from "react";
import { api } from "../../lib/api.js";
import { useToast } from "../../state/ToastContext.jsx";
import Icon from "../Icon.jsx";

const EMPTY = { learned: { orders: 0, dishes: [], cuisines: [], spice: null }, notes: [] };

export default function MemoryCard() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api
      .preferences(controller.signal)
      .then(setData)
      .catch(() => setData(EMPTY));
    return () => controller.abort();
  }, []);

  const add = useCallback(
    async (event) => {
      event.preventDefault();
      if (!text.trim() || busy) return;
      setBusy(true);
      setError("");
      try {
        setData(await api.addNote(text));
        setText("");
      } catch (failure) {
        setError(failure.message);
      } finally {
        setBusy(false);
      }
    },
    [text, busy],
  );

  const remove = async (id) => {
    try {
      setData(await api.removeNote(id));
    } catch (failure) {
      toast(failure.message, { tone: "error" });
    }
  };

  const view = data || EMPTY;
  const { learned, notes } = view;
  const nothing = !learned.orders && !notes.length;

  return (
    <section className="card stack memory-card" aria-labelledby="memory-title">
      <div>
        <h2 id="memory-title" className="card-title">
          What Genie remembers
        </h2>
        <p className="muted">
          Genie learns from your orders and from notes you write. It uses this to suggest things, never to order by itself,
          and it can never change your diet, allergens or budget.
        </p>
      </div>
      {data === null ? (
        <div className="skeleton" style={{ height: 70 }} />
      ) : nothing ? (
        <p className="muted">Nothing yet. After your first order, your favourites show up here.</p>
      ) : (
        <ul className="memory-facts">
          {learned.dishes.length ? (
            <li>
              <b>Often ordered</b>
              <span>{learned.dishes.map((d) => (d.count > 1 ? `${d.name} (${d.count}x)` : d.name)).join(", ")}</span>
            </li>
          ) : null}
          {learned.cuisines.length ? (
            <li>
              <b>Likes</b>
              <span>{learned.cuisines.join(", ")}</span>
            </li>
          ) : null}
          {learned.spice !== null ? (
            <li>
              <b>Usual spice</b>
              <span>{learned.spice} of 5</span>
            </li>
          ) : null}
        </ul>
      )}
      <div>
        <h3 className="memory-sub">Your notes</h3>
        {notes.length ? (
          <ul className="memory-notes">
            {notes.map((note) => (
              <li key={note.id}>
                <span className="grow">{note.text}</span>
                <button type="button" className="icon-btn" onClick={() => remove(note.id)} aria-label={`Remove note: ${note.text}`}>
                  <Icon name="x" size={16} />
                </button>
              </li>
            ))}
          </ul>
        ) : null}
        <form className="memory-form" onSubmit={add}>
          <label htmlFor="memory-note" className="sr-only">
            Add a note for Genie
          </label>
          <input
            id="memory-note"
            className="input"
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={100}
            placeholder="For example: I like it extra spicy"
            aria-invalid={Boolean(error)}
          />
          <button type="submit" className="btn" disabled={busy || !text.trim()}>
            Add note
          </button>
        </form>
        {error ? (
          <p className="field-error" role="alert">
            {error}
          </p>
        ) : null}
      </div>
    </section>
  );
}
