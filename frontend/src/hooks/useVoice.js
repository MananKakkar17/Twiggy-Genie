import { useCallback, useEffect, useRef, useState } from "react";
import { recognitionClass, voiceProblem } from "../lib/speech.js";

export default function useVoice(lang, onTranscript) {
  const [listening, setListening] = useState(false);
  const [problem, setProblem] = useState("");
  const recognition = useRef(null);
  const handler = useRef(onTranscript);
  const Ctor = recognitionClass();

  useEffect(() => {
    handler.current = onTranscript;
  }, [onTranscript]);

  useEffect(
    () => () => {
      recognition.current?.abort();
    },
    [],
  );

  const stop = useCallback(() => {
    recognition.current?.stop();
  }, []);

  const start = useCallback(() => {
    if (!Ctor || recognition.current) return;
    const rec = new Ctor();
    rec.lang = lang;
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    rec.onresult = (event) => {
      let spoken = "";
      for (let i = 0; i < event.results.length; i += 1) spoken += event.results[i][0].transcript;
      handler.current(spoken, event.results[event.results.length - 1].isFinal);
    };
    rec.onerror = (event) => {
      if (event.error !== "aborted") setProblem(voiceProblem(event.error));
    };
    rec.onend = () => {
      recognition.current = null;
      setListening(false);
    };
    recognition.current = rec;
    setProblem("");
    try {
      rec.start();
      setListening(true);
    } catch {
      recognition.current = null;
      setProblem(voiceProblem("other"));
    }
  }, [Ctor, lang]);

  return { supported: Boolean(Ctor), listening, problem, start, stop };
}
