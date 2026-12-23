def _money(amount: int) -> str:
    return f"₹{amount:,}"


def preview_text(preview: dict) -> str:
    lines = [f"Here's your order from **{preview['restaurant']['name']}**:"]
    for item in preview["items"]:
        lines.append(f"- {item['quantity']} × {item['name']}: {_money(item['line_total'])}")
    lines.append(
        f"**Total {_money(preview['total'])}**, about {preview['eta_minutes']} min, "
        f"delivering to {preview['delivering_to']}."
    )
    for warning in preview["warnings"]:
        lines.append(f"Heads up: {warning['message']}")
    lines.append("Reply **yes** to place it, or tell me what to change.")
    return "\n".join(lines)


def acknowledgement_text(messages: list[str]) -> str:
    lines = ["Before I place this, please note:"]
    lines.extend(f"- {message}" for message in messages)
    lines.append("Say **yes** once more to place it anyway, or tell me what to change.")
    return "\n".join(lines)


def order_text(order: dict) -> str:
    return (
        f"**Order placed.** #{order['order_id'][:8]} from {order['restaurant']['name']}, "
        f"{_money(order['total'])}. It should reach you in about "
        f"{order['eta_minutes_remaining']} min. Ask me where your order is any time."
    )


def place_failure_text(code: str, message: str) -> str:
    if code == "CONFIRMATION_EXPIRED":
        return "That preview expired. Tell me to preview again and I'll refresh it."
    if code in {"CART_CHANGED", "CONFIRMATION_NOT_FOUND", "CART_EMPTY"}:
        return (
            "Your cart changed since that preview, so I did not place anything. "
            "Want a fresh preview?"
        )
    if code == "CONFIRMATION_USED":
        return "That order was already placed. Ask me where it is."
    return f"I could not place the order: {message}"


def busy_text(retry_after: float) -> str:
    seconds = max(round(retry_after), 5)
    return (
        "I've hit the free AI limit for the moment, so I can't think right now. "
        f"Please try again in about {seconds} seconds. "
        "You can still browse and order from the menu."
    )


STATUS_WORDS = {
    "PLACED": "placed and waiting for the restaurant",
    "ACCEPTED": "accepted by the restaurant",
    "PREPARING": "being prepared",
    "OUT_FOR_DELIVERY": "out for delivery",
    "DELIVERED": "delivered",
    "CANCELLED": "cancelled",
}


def order_status_text(order: dict) -> str:
    short = order["order_id"][:8]
    name = order["restaurant"]["name"]
    status = order["status"]
    words = STATUS_WORDS.get(status, status.lower())
    if status == "CANCELLED":
        reason = f" ({order['cancel_reason']})" if order.get("cancel_reason") else ""
        return f"Order #{short} from {name} is **cancelled**{reason}."
    if status == "DELIVERED":
        return f"Order #{short} from {name} was **delivered**."
    return (
        f"Order #{short} from {name} is **{words}**, about "
        f"{order['eta_minutes_remaining']} min to go."
    )
