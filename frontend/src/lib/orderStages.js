export const STAGES = [
  { key: "PLACED", label: "Placed", hint: "Waiting for the restaurant" },
  { key: "ACCEPTED", label: "Accepted", hint: "The restaurant has your order" },
  { key: "PREPARING", label: "Preparing", hint: "Being cooked" },
  { key: "OUT_FOR_DELIVERY", label: "Out for delivery", hint: "On its way to you" },
  { key: "DELIVERED", label: "Delivered", hint: "Enjoy your meal" },
];

export const ACTIVE_STATUSES = new Set(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]);

export function stageIndex(status) {
  return STAGES.findIndex((stage) => stage.key === status);
}

export function isActive(status) {
  return ACTIVE_STATUSES.has(status);
}

export function statusLabel(status) {
  if (status === "CANCELLED") return "Cancelled";
  return STAGES[stageIndex(status)]?.label ?? status;
}

export function stageTimes(history = []) {
  const times = {};
  history.forEach((point) => {
    if (!(point.status in times)) times[point.status] = point.at;
  });
  return times;
}

export function pickLiveOrder(orders) {
  return orders.find((o) => isActive(o.status)) || orders[0] || null;
}

export const UPDATE_TEXT = {
  PLACED: "Your order was placed.",
  ACCEPTED: "The restaurant accepted your order.",
  PREPARING: "Your food is being cooked.",
  OUT_FOR_DELIVERY: "Your order is on its way.",
  DELIVERED: "Delivered. Enjoy your meal!",
  CANCELLED: "This order was cancelled.",
};
