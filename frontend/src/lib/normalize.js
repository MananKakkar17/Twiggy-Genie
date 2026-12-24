function address(source) {
  if (typeof source.delivering_to === "string" && source.delivering_to) return source.delivering_to;
  const place = source.delivery_address;
  if (!place) return "";
  return [place.address_line, place.locality, place.city].filter(Boolean).join(", ");
}

function lines(items = []) {
  return items.map((item) => ({
    dish_id: item.dish_id,
    name: item.name,
    quantity: item.quantity,
    unit_price: item.unit_price,
    line_total: item.line_total,
    veg_type: item.veg_type ?? null,
    allergens: item.allergens ?? [],
  }));
}

function ref(restaurant) {
  if (!restaurant) return null;
  return { id: restaurant.id, name: restaurant.name, is_open: restaurant.is_open ?? true };
}

export function normalizeCart(cart) {
  if (!cart) return emptyCart();
  return {
    restaurant: ref(cart.restaurant),
    items: lines(cart.items),
    item_count: cart.item_count ?? (cart.items || []).reduce((n, i) => n + i.quantity, 0),
    subtotal: cart.subtotal ?? cart.total ?? 0,
    total: cart.total ?? 0,
    eta_minutes: cart.eta_minutes ?? null,
    budget: cart.budget ?? 0,
    can_checkout: Boolean(cart.can_checkout),
    issues: cart.issues || [],
    warnings: cart.warnings || [],
    address: address(cart),
  };
}

export function emptyCart() {
  return {
    restaurant: null,
    items: [],
    item_count: 0,
    subtotal: 0,
    total: 0,
    eta_minutes: null,
    budget: 0,
    can_checkout: false,
    issues: [],
    warnings: [],
    address: "",
  };
}

export function normalizePreview(preview, receivedAt = Date.now()) {
  const seconds = Number(preview.expires_in_seconds);
  const parsed = preview.expires_at ? Date.parse(preview.expires_at) : NaN;
  const expiresAt = Number.isFinite(seconds) ? receivedAt + seconds * 1000 : parsed;
  return {
    confirmation_id: preview.confirmation_id,
    expires_at_ms: Number.isFinite(expiresAt) ? expiresAt : receivedAt,
    restaurant: ref(preview.restaurant),
    items: lines(preview.items),
    subtotal: preview.subtotal ?? preview.total,
    total: preview.total,
    eta_minutes: preview.eta_minutes,
    budget: preview.budget,
    warnings: preview.warnings || [],
    acknowledgement_required: preview.acknowledgement_required || [],
    address: address(preview),
  };
}

export function normalizeOrder(order) {
  return {
    id: String(order.order_id ?? order.id),
    status: order.status,
    restaurant: ref(order.restaurant),
    items: lines(order.items),
    subtotal: order.subtotal ?? order.total,
    total: order.total,
    eta_minutes: order.eta_minutes,
    eta_minutes_remaining: order.eta_minutes_remaining ?? 0,
    estimated_delivery_at: order.estimated_delivery_at || null,
    placed_at: order.placed_at || order.history?.[0]?.at || null,
    can_cancel: Boolean(order.can_cancel),
    cancel_reason: order.cancel_reason ?? null,
    history: (order.history || []).map((point) => ({ status: point.status, at: point.at })),
    address: address(order),
  };
}

export function cartSignature(items = []) {
  return items
    .map((item) => `${item.dish_id}:${item.quantity}`)
    .sort()
    .join("|");
}
