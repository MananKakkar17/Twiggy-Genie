import { useEffect, useState } from "react";
import { api } from "../lib/api.js";

export default function useSuggestions() {
  const [data, setData] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    api
      .suggestions(controller.signal)
      .then(setData)
      .catch(() => setData({ items: [] }));
    return () => controller.abort();
  }, []);
  return data;
}
