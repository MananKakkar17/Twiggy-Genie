import { useCallback, useSyncExternalStore } from "react";
import { paymentReference, paymentsSnapshot, recordPayment, subscribePayments } from "../lib/payments.js";
import { useAuth } from "../state/AuthContext.jsx";

export default function usePayments() {
  const { user } = useAuth();
  const userId = user.id;
  const paid = useSyncExternalStore(subscribePayments, () => paymentsSnapshot(userId));

  const pay = useCallback(
    (orderId, method) => {
      const entry = { method, paidAt: new Date().toISOString(), reference: paymentReference(orderId) };
      recordPayment(userId, orderId, entry);
      return entry;
    },
    [userId],
  );

  return { paid, pay };
}
