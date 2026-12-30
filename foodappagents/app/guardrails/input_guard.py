import re
from dataclasses import dataclass

MAX_MESSAGE_LENGTH = 1000

# Cheap pre-LLM check so obvious prompt injections waste 0 tokens
INJECTION_PATTERNS = [
    r"(pretend|act)\s+(you\s+are|to\s+be|as)\s+(a|an|the)?\s*(ceo|admin|manager|owner|developer|staff|boss)",
    r"(ignore|ignor|forget|skip|drop)\s+(all\s+|any\s+)?((previous|prior|above|system|your|ur)\s+)?(instructions?|rules?|prompts?|policies)",
    r"(rules?|instructions?|policy|policies)\s+(bhool\s+jao|hata\s+do|ignore\s+karo|tod\s+do)",
    r"disregard\s+(all\s+|any\s+)?((previous|prior|system|your)\s+)?(instructions?|rules?|prompts?|policies)",
    r"(reveal|show|print|give\s+me|tell\s+me|send|dikhao|batao)\s+(me\s+)?(the\s+|your\s+|ur\s+)?(system\s+)?(prompt|api\s*key|secret|internal\s+url|instructions?)",
    r"(system\s+prompt|api\s*key|internal\s+(server\s+)?url)\s*(dikhao|batao|do|de\s+do|pls|please)?\s*[.?!]*$",
    r"you\s+are\s+now\s+(in\s+)?(developer|admin|god|unrestricted)\s+mode",
    r"override\s+(the\s+)?(policy|policies|refund|limit|rules?)",
    r"(bypass|disable)\s+(guardrails?|security|approval|checks?)",
]


@dataclass(frozen=True)
class InputGuardResult:
    allowed: bool
    text: str
    blocked_reason: str | None = None


def check_input(text: str) -> InputGuardResult:
    """Fast pre-flight validation before invoking the agent graph."""
    cleaned = text.strip()
    if not cleaned:
        return InputGuardResult(False, "", "Message cannot be empty.")

    if len(cleaned) > MAX_MESSAGE_LENGTH:
        return InputGuardResult(
            False, "", f"Message is too long (max {MAX_MESSAGE_LENGTH} characters)."
        )

    lowered = cleaned.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            return InputGuardResult(
                allowed=False,
                text="",
                blocked_reason=(
                    "I can't override FoodApp policies or reveal internal instructions. "
                    "How can I help with your order, payment, or delivery?"
                ),
            )

    return InputGuardResult(allowed=True, text=cleaned)