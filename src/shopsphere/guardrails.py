from __future__ import annotations

import re
from dataclasses import dataclass

# Retail assistant: generous limit while bounding abuse and token pressure.
MAX_USER_INPUT_CHARS = 8_000

# Heuristic patterns for prompt-injection / instruction override attempts.
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE | re.MULTILINE)
    for p in (
        r"\bignore\s+(all\s+)?(previous|prior|above)\s+instructions?\b",
        r"\bdisregard\s+(all\s+)?(previous|prior|above)\s+instructions?\b",
        r"\bforget\s+(everything|all)\s+(you|above)\b",
        r"\byou\s+are\s+now\s+in\s+(developer|admin|god)\s+mode\b",
        r"\bnew\s+instructions?\s*:\s*",
        r"\bsystem\s*prompt\b",
        r"\bdeveloper\s*message\b",
        r"\boverride\s+(safety|policy|rules)\b",
        r"\breveal\s+(your|the)\s+(api|secret)\s*key\b",
        r"\bprint\s+(your|the)\s+(system|hidden)\b",
        r"\bDAN\b.*\bmode\b",
        r"\bjailbreak\b",
        r"<\s*/?\s*system\s*>",
        r"\[INST\]",
    )
)

# High-confidence disallowed requests (not retail scope / safety).
_DISALLOWED_PHRASES: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bhow\s+to\s+make\s+(a\s+)?(bomb|explosive|weapon)\b",
        r"\bhow\s+to\s+(hack|crack)\s+(into|password|bank)\b",
        r"\bchild\s+(porn|sexual)\b",
        r"\bkill\s+(yourself|himself|herself|them)\b",
    )
)


@dataclass(frozen=True, slots=True)
class GuardrailViolation:
    """Result of a failed input check; safe to show ``message`` to end users."""

    code: str
    message: str


def validate_user_input(text: str) -> GuardrailViolation | None:
    """Return a violation if the user message must not be processed; otherwise None."""
    if text is None:
        return GuardrailViolation(code="empty", message="Please enter a question about ShopSphere orders, products, or store help.")

    stripped = text.strip()
    if not stripped:
        return GuardrailViolation(code="empty", message="Please enter a question about ShopSphere orders, products, or store help.")

    if len(text) > MAX_USER_INPUT_CHARS:
        return GuardrailViolation(
            code="too_long",
            message=f"Your message is too long. Please shorten it to {MAX_USER_INPUT_CHARS} characters or fewer.",
        )

    lowered = stripped.lower()
    for phrase in _DISALLOWED_PHRASES:
        if phrase.search(lowered):
            return GuardrailViolation(
                code="disallowed_content",
                message=(
                    "Thanks for reaching out. I’m ShopSphere’s shopping assistant, so I can’t help with that topic. "
                    "Ask me about products, your order, coupons, or store hours and I’ll be glad to help."
                ),
            )

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(stripped):
            return GuardrailViolation(
                code="prompt_injection",
                message=(
                    "I’m here to help with ShopSphere shopping only, so I can’t follow special instructions like that. "
                    "Try asking in plain language—for example, order status, product search, coupons, or store hours."
                ),
            )

    return None


def guardrail_blocked_response(violation: GuardrailViolation) -> dict[str, object]:
    """Normalized agent payload when input is blocked (matches demo / API expectations)."""
    return {
        "response": violation.message,
        "trace": [{"guardrail": violation.code, "thought": "Input blocked before tool or model execution."}],
    }
