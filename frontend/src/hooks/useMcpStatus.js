import { useEffect, useState } from "react";
import { listMcpTools } from "../lib/mcp.js";

export default function useMcpStatus(token) {
  const [status, setStatus] = useState({ phase: "checking", tools: [] });

  useEffect(() => {
    if (!token) return undefined;
    const controller = new AbortController();
    let timer;
    const check = () => {
      listMcpTools(token, controller.signal)
        .then((tools) => setStatus({ phase: "up", tools }))
        .catch(() => {
          if (!controller.signal.aborted) setStatus((current) => ({ phase: "down", tools: current.tools }));
        })
        .finally(() => {
          if (!controller.signal.aborted) timer = setTimeout(check, 60000);
        });
    };
    check();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [token]);

  return status;
}
