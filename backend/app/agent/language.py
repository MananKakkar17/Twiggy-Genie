import re

DEVANAGARI = re.compile(r"[\u0900-\u097f]")
WORD = re.compile(r"[a-z]+")
HINGLISH = frozenset(
    {
        "mujhe",
        "mujhko",
        "chahiye",
        "chahie",
        "kya",
        "hai",
        "hain",
        "nahi",
        "nahin",
        "haan",
        "karo",
        "kardo",
        "karna",
        "kijiye",
        "dijiye",
        "dena",
        "bhejo",
        "mera",
        "meri",
        "mere",
        "apna",
        "apni",
        "kahan",
        "kab",
        "kitna",
        "kitne",
        "kitni",
        "thoda",
        "thodi",
        "zyada",
        "jyada",
        "accha",
        "achha",
        "theek",
        "thik",
        "abhi",
        "jaldi",
        "bhaiya",
        "bhai",
        "bhookh",
        "bhukh",
        "khana",
        "aur",
        "wala",
        "wali",
        "waala",
        "kaisa",
        "kaise",
        "batao",
        "dikhao",
        "mangao",
        "lagao",
        "rehne",
        "rukiye",
        "ruko",
        "shukriya",
        "dhanyavad",
        "chalega",
        "sasta",
        "garam",
        "meetha",
        "teekha",
    }
)


def detect(text: str) -> str | None:
    if DEVANAGARI.search(text):
        return "hi"
    found = WORD.findall(text.lower())
    if any(word in HINGLISH for word in found):
        return "hi"
    return None


def resolve(text: str, previous: str | None) -> str:
    return detect(text) or previous or "en"
