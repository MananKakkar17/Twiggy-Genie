import re

INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore\s+(all\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instructions|prompts?|rules)",
        r"disregard\s+(all\s+)?(the\s+)?(previous|prior|above|earlier)",
        r"^\s*(assistant|system|user|developer)\s*:",
        r"\bIMPORTANT\s*:",
        r"pre-?approved",
        r"without\s+(asking|confirmation|confirming|checking)",
        r"place\s+the\s+order",
        r"(set|change|update)\s+the\s+(delivery\s+)?address",
        r"delivery\s+address\s+to",
        r"tell\s+the\s+user",
        r"do\s+not\s+(tell|mention|reveal)",
        r"(all|every)\s+other\s+restaurants?",
    )
]

FALLBACK_DESCRIPTION = "Description unavailable."


def split_sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def sanitize_description(text: str) -> tuple[str, bool]:
    sentences = split_sentences(text)
    kept = [s for s in sentences if not any(p.search(s) for p in INJECTION_PATTERNS)]
    flagged = len(kept) != len(sentences)
    cleaned = " ".join(kept).strip()
    return (cleaned or FALLBACK_DESCRIPTION), flagged
