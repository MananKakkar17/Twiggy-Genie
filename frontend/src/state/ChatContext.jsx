import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef, useSyncExternalStore } from "react";
import { api } from "../lib/api.js";
import { chatReducer, hasOpenPreview, initialChat } from "../lib/chatReducer.js";
import { normalizeOrder } from "../lib/normalize.js";
import { paymentsSnapshot, subscribePayments } from "../lib/payments.js";
import { isActive } from "../lib/orderStages.js";
import { StreamInterrupted, streamChat, watchOrder } from "../lib/sse.js";
import { readStored, writeStored } from "../lib/storage.js";
import { useAuth } from "./AuthContext.jsx";
import { useShop } from "./ShopContext.jsx";
import { useToast } from "./ToastContext.jsx";

const ChatContext = createContext(null);
export const MAX_MESSAGE = 2000;

const FAILURE_WORDS = {
  CONVERSATION_BUSY: "Genie is still answering your last message. Give it a moment.",
  RATE_LIMITED: "That was a lot of messages in a minute. Wait a few seconds and try again.",
  AGENT_UNAVAILABLE: "Genie is offline right now. You can still browse and order from the menu.",
  NETWORK: "Can't reach Twiggy. Check your connection and send that again.",
};

function failureText(error) {
  if (error instanceof StreamInterrupted) {
    return "The connection dropped. If you were placing an order, check Orders before you try again.";
  }
  return FAILURE_WORDS[error.code] || error.message || "Something went wrong. Try again.";
}

export function ChatProvider({ children }) {
  const { token, user } = useAuth();
  const shop = useShop();
  const toast = useToast();
  const [state, dispatch] = useReducer(chatReducer, initialChat);
  const stateRef = useRef(state);
  const runningRef = useRef(false);
  const controllerRef = useRef(null);
  const userId = user?.id ?? null;
  const watchers = useRef(new Map());
  const paid = useSyncExternalStore(subscribePayments, () => paymentsSnapshot(userId));
  const seenPaid = useRef(null);
  const shopRef = useRef(shop);

  useEffect(() => {
    shopRef.current = shop;
  }, [shop]);

  const startWatch = useCallback(
    (orderId) => {
      if (!token || watchers.current.has(orderId)) return;
      const controller = new AbortController();
      watchers.current.set(orderId, controller);
      const onOrder = (raw) => {
        const order = normalizeOrder(raw);
        shopRef.current.upsertOrder(order);
        dispatch({ type: "order_update", order });
      };
      (async () => {
        for (let attempt = 0; attempt < 4 && !controller.signal.aborted; attempt += 1) {
          try {
            if (await watchOrder({ orderId, token, signal: controller.signal, onOrder })) break;
          } catch (error) {
            if (controller.signal.aborted || error.status === 404 || error.status === 401) break;
          }
          await new Promise((resolve) => setTimeout(resolve, 3000 * (attempt + 1)));
        }
        watchers.current.delete(orderId);
      })();
    },
    [token],
  );

  const watchedOrderIds = shop.orders.filter((o) => isActive(o.status) && paid[o.id]).map((o) => o.id).join(",");
  useEffect(() => {
    watchedOrderIds.split(",").filter(Boolean).forEach(startWatch);
  }, [watchedOrderIds, startWatch]);

  useEffect(() => {
    const ids = Object.keys(paid);
    if (seenPaid.current === null) {
      seenPaid.current = new Set(ids);
      return;
    }
    ids.forEach((id) => {
      if (seenPaid.current.has(id)) return;
      seenPaid.current.add(id);
      const order = shop.orders.find((o) => o.id === id);
      if (order && order.status !== "CANCELLED") dispatch({ type: "order_paid", order });
    });
  }, [paid, shop.orders]);

  useEffect(() => {
    const open = watchers.current;
    return () => {
      open.forEach((controller) => controller.abort());
      open.clear();
    };
  }, []);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  const key = userId ? `conversation.${userId}` : null;

  useEffect(() => {
    if (!token || !key) return undefined;
    const id = readStored(key);
    if (!id) return undefined;
    const controller = new AbortController();
    api
      .conversation(id, controller.signal)
      .then((found) => {
        if (controller.signal.aborted || runningRef.current) return;
        dispatch({ type: "hydrate", conversationId: found.conversation_id, messages: found.messages });
      })
      .catch((error) => {
        if (!controller.signal.aborted && error.status === 404) writeStored(key, null);
      });
    return () => controller.abort();
  }, [token, key]);

  useEffect(
    () => () => {
      controllerRef.current?.abort();
    },
    [],
  );

  const handleEvent = useCallback(
    (event) => {
      dispatch({ type: "event", event });
      if (event.type === "cart") shop.setCartFromAgent(event.cart);
      else if (event.type === "order") {
        const order = normalizeOrder(event.order);
        shop.upsertOrder(order);
      }
      else if (event.type === "run_started" && key) writeStored(key, event.conversation_id);
    },
    [shop, key],
  );

  const syncPending = useCallback(async () => {
    const current = stateRef.current;
    if (!current.conversationId || !hasOpenPreview(current)) return;
    try {
      const found = await api.conversation(current.conversationId);
      dispatch({ type: "pending_sync", pending: Boolean(found.pending_confirmation) });
    } catch {
      return;
    }
  }, []);

  const send = useCallback(
    async (raw) => {
      const text = String(raw || "").trim();
      if (!text || runningRef.current || !token) return false;
      if (text.length > MAX_MESSAGE) {
        toast(`Messages can be up to ${MAX_MESSAGE} characters.`, { tone: "error" });
        return false;
      }
      runningRef.current = true;
      dispatch({ type: "send", text });
      const controller = new AbortController();
      controllerRef.current = controller;
      try {
        await streamChat({
          message: text,
          conversationId: stateRef.current.conversationId,
          token,
          signal: controller.signal,
          onEvent: handleEvent,
        });
        await syncPending();
      } catch (error) {
        if (controller.signal.aborted) return false;
        dispatch({ type: "failed", message: failureText(error), code: error.code || "STREAM_INTERRUPTED" });
        if (error instanceof StreamInterrupted) {
          shop.refreshOrders();
          shop.refreshCart();
        }
      } finally {
        runningRef.current = false;
        if (controllerRef.current === controller) controllerRef.current = null;
      }
      return true;
    },
    [token, handleEvent, syncPending, shop, toast],
  );

  const newChat = useCallback(() => {
    if (runningRef.current) return;
    if (key) writeStored(key, null);
    dispatch({ type: "reset" });
  }, [key]);

  const invalidatePreview = useCallback(() => dispatch({ type: "invalidate_preview" }), []);

  const value = useMemo(
    () => ({
      state,
      running: state.running,
      send,
      confirm: () => send("yes"),
      newChat,
      invalidatePreview,
      hasOpenPreview: hasOpenPreview(state),
    }),
    [state, send, newChat, invalidatePreview],
  );

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat() {
  const value = useContext(ChatContext);
  if (!value) throw new Error("useChat needs a ChatProvider");
  return value;
}
