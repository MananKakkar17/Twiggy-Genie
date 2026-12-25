export const VOICE_LANGS = [
  { key: "en-IN", label: "English", short: "EN" },
  { key: "hi-IN", label: "Hindi or Hinglish", short: "हिं" },
];

export function recognitionClass() {
  if (typeof window === "undefined") return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

export function speechOutSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
}

export function joinSpoken(base, spoken) {
  const head = String(base || "").trimEnd();
  const tail = String(spoken || "").trim();
  if (!tail) return head;
  return head ? `${head} ${tail}` : tail;
}

export function plainSpeech(text) {
  return String(text || "")
    .replace(/#([0-9a-f]{8})\b/gi, "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/[`_*#>]/g, "")
    .replace(/^\s*[-•]\s+/gm, "")
    .replace(/₹\s?([\d,]+)/g, "$1 rupees")
    .replace(/\s*\n+\s*/g, ". ")
    .replace(/\s{2,}/g, " ")
    .trim();
}

export function lastAssistantText(turns) {
  for (let i = turns.length - 1; i >= 0; i -= 1) {
    const turn = turns[i];
    if (turn.role === "assistant") {
      return (turn.blocks || [])
        .filter((block) => block.kind === "text")
        .map((block) => block.text)
        .join("\n");
    }
  }
  return "";
}

export function voiceProblem(code) {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "The microphone is blocked. Allow it in the address bar, then try again.";
    case "no-speech":
      return "I did not hear anything. Tap the microphone and speak.";
    case "audio-capture":
      return "No microphone was found.";
    case "network":
      return "Voice needs an internet connection.";
    case "language-not-supported":
      return "This browser cannot listen in that language.";
    default:
      return "Voice stopped. Try again, or type instead.";
  }
}
