import { useRef, useState } from "react";
import useVoiceInput from "../../hooks/useVoiceInput.js";
import { MAX_MESSAGE, useChat } from "../../state/ChatContext.jsx";
import Icon from "../Icon.jsx";
import VoiceButtons, { VoiceNotes } from "./VoiceButtons.jsx";

export default function Composer({ suggestions = [], placeholder = "Ask Genie to order..." }) {
  const chat = useChat();
  const [text, setText] = useState("");
  const ref = useRef(null);
  const tooLong = text.length > MAX_MESSAGE;
  const send = async (value) => {
    const clean = value.trim();
    if (!clean || chat.running || clean.length > MAX_MESSAGE) return;
    setText("");
    const sent = await chat.send(clean);
    if (!sent) setText(value);
  };
  const input = useVoiceInput(text, setText, () => ref.current?.focus(), send);

  const submit = (value = text) => {
    input.voice.stop();
    return send(value);
  };

  return (
    <div className="composer">
      {suggestions.length ? (
        <ul className="chips" aria-label="Suggestions">
          {suggestions.map((s) => (
            <li key={s}>
              <button type="button" className="chip" onClick={() => submit(s)} disabled={chat.running}>
                {s}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      <form
        className="composer-box"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <label htmlFor="composer-input" className="sr-only">
          Message Genie
        </label>
        <textarea
          id="composer-input"
          ref={ref}
          rows={1}
          value={text}
          placeholder={placeholder}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              submit();
            }
          }}
          aria-describedby={tooLong ? "composer-limit" : undefined}
          aria-invalid={tooLong}
        />
        <VoiceButtons input={input} />
        <button type="submit" className="send-btn" disabled={chat.running || !text.trim() || tooLong} aria-label="Send message">
          {chat.running ? <span className="spinner" aria-hidden="true" /> : <Icon name="send" size={18} strokeWidth={2.2} />}
        </button>
      </form>
      <VoiceNotes input={input} />
      {tooLong ? (
        <p id="composer-limit" className="field-error" role="alert">
          That is {text.length - MAX_MESSAGE} characters over the {MAX_MESSAGE} limit.
        </p>
      ) : null}
    </div>
  );
}
