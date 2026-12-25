import { VOICE_LANGS } from "../../lib/speech.js";
import Icon from "../Icon.jsx";

export default function VoiceButtons({ input }) {
  const { voice, lang, speak, canSpeak, toggleMic, chooseLang, toggleSpeak } = input;
  const current = VOICE_LANGS.find((l) => l.key === lang) || VOICE_LANGS[0];
  return (
    <>
      {voice.supported ? (
        <button
          type="button"
          className="lang-btn"
          onClick={chooseLang}
          disabled={voice.listening}
          aria-label={`Voice language: ${current.label}. Tap to change.`}
        >
          {current.short}
        </button>
      ) : null}
      {canSpeak ? (
        <button type="button" className={`tool-btn ${speak ? "is-on" : ""}`} onClick={toggleSpeak} aria-pressed={speak} aria-label="Read Genie's replies aloud">
          <Icon name="volume" size={18} />
        </button>
      ) : null}
      {voice.supported ? (
        <button
          type="button"
          className={`tool-btn mic-btn ${voice.listening ? "is-listening" : ""}`}
          onClick={toggleMic}
          aria-pressed={voice.listening}
          aria-label={voice.listening ? "Stop listening" : "Speak your order"}
        >
          <Icon name="mic" size={18} />
        </button>
      ) : null}
    </>
  );
}

export function VoiceNotes({ input }) {
  const { voice } = input;
  return (
    <>
      <p className="sr-only" role="status" aria-live="polite">
        {voice.listening ? "Listening" : ""}
      </p>
      {voice.listening ? (
        <p className="voice-hint" aria-hidden="true">
          Listening... say what you want. It sends when you stop talking.
        </p>
      ) : null}
      {voice.problem ? (
        <p className="field-error" role="alert">
          {voice.problem}
        </p>
      ) : null}
    </>
  );
}
