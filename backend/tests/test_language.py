import pytest

from app.agent import language
from app.agent.present import (
    acknowledgement_text,
    busy_text,
    order_status_text,
    order_text,
    place_failure_text,
    preview_text,
    warning_text,
)

PREVIEW = {
    "restaurant": {"name": "Chaat Hub 1"},
    "items": [{"quantity": 2, "name": "Dosa", "line_total": 400}],
    "total": 2500,
    "eta_minutes": 30,
    "delivering_to": "Indiranagar",
    "warnings": [
        {"code": "OVER_BUDGET", "message": "english over budget"},
        {"code": "HIGH_VALUE", "message": "english high value"},
    ],
}
ORDER = {
    "order_id": "abcdef12-0000",
    "restaurant": {"name": "Chaat Hub 1"},
    "total": 400,
    "eta_minutes_remaining": 12,
    "status": "PREPARING",
}


@pytest.mark.parametrize(
    "text",
    [
        "mujhe dosa chahiye",
        "haan",
        "mera order kahan hai",
        "kitna time lagega",
        "ek paneer dena",
        "मुझे डोसा चाहिए",
        "bhaiya jaldi karo",
        "sasta kuch batao",
    ],
)
def test_hinglish_and_hindi_are_detected(text):
    assert language.detect(text) == "hi"


@pytest.mark.parametrize(
    "text",
    [
        "yes",
        "ok",
        "order a masala dosa",
        "Dinner for two under 600",
        "where is my order",
        "I want something spicy",
        "paneer butter masala",
        "do it",
        "add one more",
    ],
)
def test_plain_english_and_neutral_words_are_not_hinglish(text):
    assert language.detect(text) is None


def test_the_language_sticks_until_the_user_changes_it():
    assert language.resolve("yes", None) == "en"
    assert language.resolve("haan", "en") == "hi"
    assert language.resolve("yes", "hi") == "hi"
    assert language.resolve("ok", "hi") == "hi"


def test_english_texts_are_unchanged_by_default():
    assert preview_text(PREVIEW).startswith("Here's your order from **Chaat Hub 1**")
    assert "Reply **yes** to place it" in preview_text(PREVIEW)
    assert "english over budget" in preview_text(PREVIEW, "en", 500)
    assert order_text(ORDER).startswith("**Order created, waiting for payment.** #abcdef12")
    assert "being prepared" in order_status_text(ORDER)
    assert acknowledgement_text(["a"]).startswith("Before I place this")
    assert place_failure_text("CART_EMPTY", "x").startswith("Your cart changed")
    assert busy_text(1).startswith("I've hit the free AI limit")


def test_hinglish_texts_keep_every_number_the_user_must_check():
    text = preview_text(PREVIEW, "hi", 500)
    assert "₹2,500" in text and "₹2,000" in text and "₹500" in text and "₹2,000" in text
    assert "30 min" in text and "Indiranagar" in text and "₹400" in text
    assert "english" not in text
    assert "**haan**" in text
    ordered = order_text(ORDER, "hi")
    assert "#abcdef12" in ordered and "₹400" in ordered and "12 min" in ordered
    status = order_status_text(ORDER, "hi")
    assert "ban raha hai" in status and "12 min" in status
    assert "ho gaya hai (x)" in order_status_text(
        {**ORDER, "status": "CANCELLED", "cancel_reason": "x"}, "hi"
    )
    assert "deliver ho gaya" in order_status_text({**ORDER, "status": "DELIVERED"}, "hi")
    assert "5 second" in busy_text(1, "hi")


def test_every_failure_code_has_a_hinglish_text():
    for code in ("CONFIRMATION_EXPIRED", "CART_CHANGED", "CONFIRMATION_USED", "OTHER"):
        text = place_failure_text(code, "boom", "hi")
        assert text and not text.startswith(("That ", "Your ", "I could"))


def test_unknown_warning_codes_fall_back_to_the_server_message():
    assert warning_text("SOMETHING", 10, 5, "hi", "original") == "original"
    assert warning_text("OVER_BUDGET", 10, 5, "en", "original") == "original"
