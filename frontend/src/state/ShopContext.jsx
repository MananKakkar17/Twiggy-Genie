import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { emptyCart, normalizeCart, normalizeOrder } from "../lib/normalize.js";
import { isActive } from "../lib/orderStages.js";
import { useAuth } from "./AuthContext.jsx";
import { useToast } from "./ToastContext.jsx";

const ShopContext = createContext(null);
const POLL_MS = 3000;

function mergeOrder(list, order) {
  const without = list.filter((o) => o.id !== order.id);
  return [order, ...without].sort((a, b) => String(b.placed_at).localeCompare(String(a.placed_at)));
}

export function ShopProvider({ children }) {
  const { token } = useAuth();
  const toast = useToast();
  const [cart, setCart] = useState(emptyCart);
  const [cartBusy, setCartBusy] = useState(false);
  const [orders, setOrders] = useState([]);
  const [ordersLoaded, setOrdersLoaded] = useState(false);
  const [replaceAsk, setReplaceAsk] = useState(null);
  const busyRef = useRef(false);

  const refreshCart = useCallback(async () => {
    try {
      setCart(normalizeCart(await api.cart()));
    } catch {
      return;
    }
  }, []);

  const refreshOrders = useCallback(async () => {
    try {
      const out = await api.orders();
      setOrders(out.orders.map(normalizeOrder));
    } catch {
      return;
    } finally {
      setOrdersLoaded(true);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    api
      .cart(controller.signal)
      .then((out) => setCart(normalizeCart(out)))
      .catch(() => {});
    api
      .orders(controller.signal)
      .then((out) => setOrders(out.orders.map(normalizeOrder)))
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted) setOrdersLoaded(true);
      });
    return () => controller.abort();
  }, []);

  const anyActive = orders.some((o) => isActive(o.status));
  useEffect(() => {
    if (!token || !anyActive) return undefined;
    const timer = setInterval(refreshOrders, POLL_MS);
    return () => clearInterval(timer);
  }, [token, anyActive, refreshOrders]);

  useEffect(() => {
    if (!token) return undefined;
    const onFocus = () => {
      refreshOrders();
      refreshCart();
    };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [token, refreshOrders, refreshCart]);

  const guarded = useCallback(
    async (work) => {
      if (busyRef.current) return { ok: false, busy: true };
      busyRef.current = true;
      setCartBusy(true);
      try {
        return await work();
      } finally {
        busyRef.current = false;
        setCartBusy(false);
      }
    },
    [],
  );

  const addDish = useCallback(
    (dish, { quantity = 1, replace = false } = {}) =>
      guarded(async () => {
        try {
          setCart(normalizeCart(await api.addToCart({ dish_id: dish.id, quantity, replace_cart: replace })));
          return { ok: true };
        } catch (error) {
          if (error.code === "DIFFERENT_RESTAURANT") {
            setReplaceAsk({ dish, quantity });
            return { ok: false, asked: true };
          }
          toast(error.message, { tone: "error", title: "Could not add it" });
          return { ok: false, error };
        }
      }),
    [guarded, toast],
  );

  const setQuantity = useCallback(
    (dishId, quantity) =>
      guarded(async () => {
        try {
          const out = quantity <= 0 ? await api.removeFromCart(dishId) : await api.setQuantity(dishId, quantity);
          setCart(normalizeCart(out));
          return { ok: true };
        } catch (error) {
          toast(error.message, { tone: "error", title: "Could not change the cart" });
          await refreshCart();
          return { ok: false, error };
        }
      }),
    [guarded, toast, refreshCart],
  );

  const clearCart = useCallback(
    () =>
      guarded(async () => {
        try {
          setCart(normalizeCart(await api.clearCart()));
          return { ok: true };
        } catch (error) {
          toast(error.message, { tone: "error", title: "Could not clear the cart" });
          return { ok: false, error };
        }
      }),
    [guarded, toast],
  );

  const confirmReplace = useCallback(async () => {
    const ask = replaceAsk;
    setReplaceAsk(null);
    if (ask) await addDish(ask.dish, { quantity: ask.quantity, replace: true });
  }, [replaceAsk, addDish]);

  const value = useMemo(
    () => ({
      cart,
      cartBusy,
      orders,
      ordersLoaded,
      replaceAsk,
      refreshCart,
      refreshOrders,
      addDish,
      setQuantity,
      clearCart,
      confirmReplace,
      cancelReplace: () => setReplaceAsk(null),
      setCartFromAgent: (raw) => setCart(normalizeCart(raw)),
      upsertOrder: (order) => setOrders((list) => mergeOrder(list, order)),
      applyOrder: (raw) => setOrders((list) => mergeOrder(list, normalizeOrder(raw))),
      placeFromReview: async (body) => {
        const order = normalizeOrder(await api.placeOrder(body));
        setOrders((list) => mergeOrder(list, order));
        await refreshCart();
        return order;
      },
    }),
    [cart, cartBusy, orders, ordersLoaded, replaceAsk, refreshCart, refreshOrders, addDish, setQuantity, clearCart, confirmReplace],
  );

  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

export function useShop() {
  const value = useContext(ShopContext);
  if (!value) throw new Error("useShop needs a ShopProvider");
  return value;
}
