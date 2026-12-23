import re

_WORD = re.compile(r"[a-z\u0900-\u097f']+")

CORE = frozenset(
    {
        "yes",
        "y",
        "yeah",
        "yep",
        "yup",
        "ya",
        "yea",
        "yess",
        "ok",
        "okay",
        "okk",
        "sure",
        "confirm",
        "confirmed",
        "proceed",
        "place",
        "haan",
        "han",
        "haa",
        "ha",
        "kar",
        "karo",
        "bilkul",
        "done",
        "thik",
        "theek",
        "absolutely",
        "definitely",
        "correct",
        "ahead",
        "हाँ",
        "हां",
        "हा",
        "ठीक",
        "जी",
    }
)
FILLER = frozenset(
    {
        "please",
        "pls",
        "plz",
        "it",
        "the",
        "this",
        "that",
        "now",
        "order",
        "my",
        "then",
        "anyway",
        "still",
        "and",
        "go",
        "ahead",
        "do",
        "dena",
        "de",
        "hai",
        "hi",
        "bhai",
        "sir",
        "thanks",
        "thank",
        "you",
        "one",
        "a",
        "an",
        "for",
        "me",
        "right",
        "away",
        "with",
        "all",
        "good",
        "great",
        "perfect",
        "lets",
        "let's",
        "let",
        "i",
        "want",
        "to",
        "its",
        "it's",
        "है",
        "दो",
        "कर",
        "करो",
    }
)
NEGATIVE = frozenset(
    {
        "no",
        "nope",
        "nah",
        "not",
        "dont",
        "don't",
        "donot",
        "never",
        "cancel",
        "stop",
        "wait",
        "hold",
        "nahi",
        "nahin",
        "na",
        "mat",
        "ruko",
        "change",
        "remove",
        "instead",
        "but",
        "except",
        "without",
        "also",
        "more",
        "add",
        "less",
        "another",
        "different",
        "wrong",
        "sorry",
        "what",
        "why",
        "how",
        "which",
        "where",
        "when",
        "नहीं",
        "मत",
    }
)
THUMBS = frozenset({"👍", "✅", "👌", "🙏"})
MAX_WORDS = 7

_NEGATIVE_START = re.compile(
    r"^\s*(no|nope|nah|nahi|nahin|नहीं|cancel|stop|wait|hold on|don'?t|rehne do|mat)\b", re.I
)
_CANCEL = re.compile(r"\b(cancel|cancle|radd|raddh|band kar|hata do)\b", re.I)
_NOT_CANCEL = re.compile(r"\b(don'?t|do not|dont|never|nahi|mat)\s+(?:\w+\s+)?cancel", re.I)


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("\u2019", "'"))


def is_affirmative(text: str) -> bool:
    stripped = text.strip()
    if stripped and all(ch in THUMBS or ch.isspace() for ch in stripped):
        return True
    if "?" in text:
        return False
    found = words(text)
    if not found or len(found) > MAX_WORDS:
        return False
    if any(w in NEGATIVE for w in found):
        return False
    if not all(w in CORE or w in FILLER for w in found):
        return False
    return any(w in CORE for w in found)


def is_decline(text: str) -> bool:
    return bool(_NEGATIVE_START.match(text))


def wants_cancel(text: str) -> bool:
    return bool(_CANCEL.search(text)) and not _NOT_CANCEL.search(text)
