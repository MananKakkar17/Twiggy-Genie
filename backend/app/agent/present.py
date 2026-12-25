def _money(amount: int) -> str:
    return f"₹{amount:,}"


def warning_text(code: str, total: int, budget: int, lang: str, fallback: str) -> str:
    if lang != "hi":
        return fallback
    if code == "OVER_BUDGET":
        return (
            f"Ye order {_money(total)} ka hai, jo aapke {_money(budget)} ke budget se "
            f"{_money(total - budget)} zyada hai."
        )
    if code == "HIGH_VALUE":
        return (
            f"Ye order {_money(total)} ka hai, {_money(2000)} se upar, isliye place karne se "
            "pehle ek baar aur confirm karna padega."
        )
    return fallback


def preview_text(preview: dict, lang: str = "en", budget: int | None = None) -> str:
    hi = lang == "hi"
    name = preview["restaurant"]["name"]
    lines = [f"Ye raha aapka order **{name}** se:" if hi else f"Here's your order from **{name}**:"]
    for item in preview["items"]:
        lines.append(f"- {item['quantity']} × {item['name']}: {_money(item['line_total'])}")
    if hi:
        lines.append(
            f"**Total {_money(preview['total'])}**, lagbhag {preview['eta_minutes']} min, "
            f"{preview['delivering_to']} pe delivery."
        )
    else:
        lines.append(
            f"**Total {_money(preview['total'])}**, about {preview['eta_minutes']} min, "
            f"delivering to {preview['delivering_to']}."
        )
    for warning in preview["warnings"]:
        message = warning_text(
            warning.get("code", ""),
            preview["total"],
            preview["total"] if budget is None else budget,
            lang,
            warning["message"],
        )
        lines.append(f"{'Dhyan dein' if hi else 'Heads up'}: {message}")
    lines.append(
        "Place karne ke liye **haan** bolein, ya batayein kya badalna hai."
        if hi
        else "Reply **yes** to place it, or tell me what to change."
    )
    return "\n".join(lines)


def acknowledgement_text(messages: list[str], lang: str = "en") -> str:
    hi = lang == "hi"
    lines = [
        "Order place karne se pehle ye dekh lijiye:" if hi else "Before I place this, please note:"
    ]
    lines.extend(f"- {message}" for message in messages)
    lines.append(
        "Phir bhi place karna hai to ek baar aur **haan** bolein, ya batayein kya badalna hai."
        if hi
        else "Say **yes** once more to place it anyway, or tell me what to change."
    )
    return "\n".join(lines)


def order_text(order: dict, lang: str = "en") -> str:
    short = order["order_id"][:8]
    name = order["restaurant"]["name"]
    if lang == "hi":
        return (
            f"**Order ban gaya, payment ka intezaar hai.** #{short} {name} se, "
            f"{_money(order['total'])}. Place karne ke liye ab payment karein, phir lagbhag "
            f"{order['eta_minutes_remaining']} min mein pahunch jayega. "
            "Kabhi bhi poochh sakte hain ki order kahan hai."
        )
    return (
        f"**Order created, waiting for payment.** #{short} from {name}, "
        f"{_money(order['total'])}. Pay now to place it, then it should reach you in about "
        f"{order['eta_minutes_remaining']} min. Ask me where your order is any time."
    )


def place_failure_text(code: str, message: str, lang: str = "en") -> str:
    hi = lang == "hi"
    if code == "CONFIRMATION_EXPIRED":
        return (
            "Wo preview expire ho gaya. Dobara preview bolein, main refresh kar dunga."
            if hi
            else "That preview expired. Tell me to preview again and I'll refresh it."
        )
    if code in {"CART_CHANGED", "CONFIRMATION_NOT_FOUND", "CART_EMPTY"}:
        return (
            "Preview ke baad cart badal gaya, isliye maine kuch place nahi kiya. "
            "Naya preview dikhaun?"
            if hi
            else "Your cart changed since that preview, so I did not place anything. "
            "Want a fresh preview?"
        )
    if code == "CONFIRMATION_USED":
        return (
            "Ye order pehle hi place ho chuka hai. Poochhiye wo kahan hai."
            if hi
            else "That order was already placed. Ask me where it is."
        )
    return (
        f"Order place nahi ho paya: {message}" if hi else f"I could not place the order: {message}"
    )


def busy_text(retry_after: float, lang: str = "en") -> str:
    seconds = max(round(retry_after), 5)
    if lang == "hi":
        return (
            "Abhi free AI ki limit poori ho gayi hai, isliye main soch nahi pa raha. "
            f"Lagbhag {seconds} second baad dobara try karein. "
            "Tab tak aap menu se browse aur order kar sakte hain."
        )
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

STATUS_WORDS_HI = {
    "PLACED": "place ho gaya, restaurant ke accept karne ka intezaar hai",
    "ACCEPTED": "restaurant ne accept kar liya",
    "PREPARING": "ban raha hai",
    "OUT_FOR_DELIVERY": "delivery ke liye nikal chuka hai",
    "DELIVERED": "deliver ho gaya",
    "CANCELLED": "cancel ho gaya",
}


def order_status_text(order: dict, lang: str = "en") -> str:
    short = order["order_id"][:8]
    name = order["restaurant"]["name"]
    status = order["status"]
    if lang == "hi":
        words = STATUS_WORDS_HI.get(status, status.lower())
        if status == "CANCELLED":
            reason = f" ({order['cancel_reason']})" if order.get("cancel_reason") else ""
            return f"Order #{short} ({name}) **cancel** ho gaya hai{reason}."
        if status == "DELIVERED":
            return f"Order #{short} ({name}) **deliver ho gaya**."
        return (
            f"Order #{short} ({name}): **{words}**, lagbhag "
            f"{order['eta_minutes_remaining']} min baaki."
        )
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
