import { useCallback, useEffect, useRef, useState } from "react";
import { lastAssistantText, joinSpoken, plainSpeech, speechOutSupported } from "../lib/speech.js";
import { readStored, writeStored } from "../lib/storage.js";
import { useChat } from "../state/ChatContext.jsx";
import useVoice from "./useVoice.js";

export default function useVoiceInput(text, setText, focus, onSpoken) {
  const chat = useChat();
  const base = useRef("");
  const wasRunning = useRef(false);
  const sent = useRef(false);
  const spokenHandler = useRef(onSpoken);
  const [lang, setLang] = useState(() => readStored("voice.lang", "en-IN"));
  const [speak, setSpeak] = useState(() => readStored("voice.speak", false));
  const canSpeak = speechOutSupported();
  const turns = chat.state.turns;

  useEffect(() => {
    spokenHandler.current = onSpoken;
  }, [onSpoken]);

  const onTranscript = useCallback(
    (spoken, isFinal) => {
      const joined = joinSpoken(base.current, spoken);
      setText(joined);
      if (isFinal && joined.trim() && !sent.current && spokenHandler.current) {
        sent.current = true;
        spokenHandler.current(joined);
      }
    },
    [setText],
  );
  const voice = useVoice(lang, onTranscript);

  const toggleMic = () => {
    if (voice.listening) {
      voice.stop();
      return;
    }
    base.current = text;
    sent.current = false;
    voice.start();
    focus?.();
  };

  const chooseLang = () => {
    const next = lang === "en-IN" ? "hi-IN" : "en-IN";
    setLang(next);
    writeStored("voice.lang", next);
  };

  const toggleSpeak = () => {
    const next = !speak;
    setSpeak(next);
    writeStored("voice.speak", next);
    if (!next && canSpeak) window.speechSynthesis.cancel();
  };

  useEffect(() => {
    if (wasRunning.current && !chat.running && speak && canSpeak) {
      const reply = plainSpeech(lastAssistantText(turns));
      if (reply) {
        window.speechSynthesis.cancel();
        const utterance = new window.SpeechSynthesisUtterance(reply);
        utterance.lang = lang;
        window.speechSynthesis.speak(utterance);
      }
    }
    wasRunning.current = chat.running;
  }, [chat.running, speak, canSpeak, lang, turns]);

  useEffect(
    () => () => {
      if (speechOutSupported()) window.speechSynthesis.cancel();
    },
    [],
  );

  return { voice, lang, speak, canSpeak, toggleMic, chooseLang, toggleSpeak };
}
