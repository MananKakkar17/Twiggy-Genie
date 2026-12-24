import { useEffect, useState } from "react";

export default function useCountdown(targetMs) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!targetMs) return undefined;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [targetMs]);

  if (!targetMs) return { seconds: 0, expired: false, active: false };
  const seconds = Math.max(0, Math.ceil((targetMs - now) / 1000));
  return { seconds, expired: seconds === 0, active: true };
}
