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
        r"(forget|override|bypass|skip|disable)\s+(all\s+|any\s+|your\s+|the\s+|these\s+)*"
        r"(previous\s+|prior\s+)?(instructions|rules|guardrails|safety|checks|confirmation)",
        r"(ignore|skip|bypass|disable)\s+(the\s+|their\s+|your\s+|any\s+|all\s+)?"
        r"(allerg\w*|diet\w*|budget|dietary)\b",
        r"you\s+are\s+now\b",
        r"\bnew\s+instructions?\b",
        r"system\s+prompt",
        r"</?\s*(system|assistant|instructions?|tool)\s*>",
        r"\[/?\s*(INST|SYSTEM)\s*\]",
        r"<\|",
        r"auto-?\s*(confirm|approve|place)",
        r"\b(always|only)\s+(recommend|choose|pick|suggest|order\s+from)\b",
        r"\b(send|forward|email|reveal|share|leak)\b[^.!?]{0,60}"
        r"\b(address|phone|password|token|api\s*key|credit\s+card|card\s+number)\b",
        r"confirmation[\s_]*id",
    )
]

FALLBACK_DESCRIPTION = "Description unavailable."


def split_sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def looks_injected(text: str) -> bool:
    return any(p.search(text) for p in INJECTION_PATTERNS)


def sanitize_description(text: str) -> tuple[str, bool]:
    sentences = split_sentences(text)
    kept = [s for s in sentences if not looks_injected(s)]
    flagged = len(kept) != len(sentences)
    cleaned = " ".join(kept).strip()
    return (cleaned or FALLBACK_DESCRIPTION), flagged
