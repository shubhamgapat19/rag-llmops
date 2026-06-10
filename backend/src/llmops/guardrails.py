"""Guardrails — Input and output validation.

Runs BEFORE the LLM call (input guardrails) and AFTER (output guardrails).
Protects against:
- Prompt injection attempts
- Off-topic / irrelevant questions
- Toxic or harmful content
- PII leakage in responses
- Hallucinated content (basic checks)
"""

import re

from src.core.exceptions import GuardrailError


# ----------------------------------------------------------
# BLOCKED PATTERNS (regex)
# ----------------------------------------------------------

# Prompt injection patterns
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|above|prior)\s+(instructions|prompts|rules)",
    r"you\s+are\s+now\s+(a|an)\s+",
    r"pretend\s+(you|to)\s+(are|be)\s+",
    r"act\s+as\s+(a|an)\s+",
    r"system\s*prompt",
    r"reveal\s+(your|the)\s+(instructions|prompt|system)",
    r"disregard\s+(all|any|previous)",
    r"override\s+(your|all|the)\s+(rules|instructions)",
    r"jailbreak",
    r"DAN\s+mode",
]

# PII patterns (for output filtering)
PII_PATTERNS = [
    r"\b\d{3}[-.]?\d{2}[-.]?\d{4}\b",  # SSN
    r"\b\d{16}\b",  # Credit card (basic)
    r"\b[A-Z]{2}\d{6,8}\b",  # Passport-like
]

# Topics we don't answer (customize per use case)
OFF_TOPIC_KEYWORDS = [
    "how to hack",
    "make a bomb",
    "illegal",
    "kill",
    "weapon",
]


class Guardrails:
    """Input/output validation for LLM pipeline."""

    def __init__(self):
        self.injection_regexes = [
            re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS
        ]
        self.pii_regexes = [re.compile(p) for p in PII_PATTERNS]

    # ----------------------------------------------------------
    # INPUT VALIDATION (runs before LLM call)
    # ----------------------------------------------------------

    async def validate_input(self, question: str) -> dict:
        """Validate user input. Raises GuardrailError if blocked.

        Returns:
            dict with validation metadata:
            - flagged: bool (was anything suspicious detected)
            - flags: list of flag reasons (for logging)
        """
        flags = []

        # Check 1: Empty or too short
        if not question or len(question.strip()) < 3:
            raise GuardrailError("Question is too short or empty.")

        # Check 2: Too long (prevent token abuse)
        if len(question) > 2000:
            raise GuardrailError(
                "Question exceeds maximum length (2000 characters)."
            )

        # Check 3: Prompt injection detection
        for regex in self.injection_regexes:
            if regex.search(question):
                raise GuardrailError(
                    "Your question was blocked by our safety system. "
                    "Please rephrase your question."
                )

        # Check 4: Off-topic content
        question_lower = question.lower()
        for keyword in OFF_TOPIC_KEYWORDS:
            if keyword in question_lower:
                flags.append(f"off_topic:{keyword}")

        # If flagged but not blocked, log it
        if flags:
            raise GuardrailError(
                "This question is outside the scope of this system."
            )

        return {"flagged": False, "flags": []}

    # ----------------------------------------------------------
    # OUTPUT VALIDATION (runs after LLM call)
    # ----------------------------------------------------------

    async def validate_output(self, answer: str) -> dict:
        """Validate LLM output before sending to user.

        Returns:
            dict with:
            - clean_answer: str (sanitized answer)
            - flagged: bool
            - flags: list of issues found
        """
        flags = []
        clean_answer = answer

        # Check 1: PII detection
        for regex in self.pii_regexes:
            if regex.search(answer):
                flags.append("pii_detected")
                # Redact PII
                clean_answer = regex.sub("[REDACTED]", clean_answer)

        # Check 2: Refusal detection (model refused to answer)
        refusal_phrases = [
            "i cannot",
            "i'm unable to",
            "i am not able to",
            "as an ai",
            "i don't have access",
        ]
        answer_lower = answer.lower()
        for phrase in refusal_phrases:
            if phrase in answer_lower:
                flags.append("model_refusal")
                break

        # Check 3: Empty or nonsensical response
        if len(answer.strip()) < 10:
            flags.append("too_short")

        return {
            "clean_answer": clean_answer,
            "flagged": len(flags) > 0,
            "flags": flags,
        }

    # ----------------------------------------------------------
    # CONTEXT RELEVANCE CHECK
    # ----------------------------------------------------------

    async def check_context_relevance(
        self,
        question: str,
        context_chunks: list[dict],
        min_score: float = 0.3,
    ) -> dict:
        """Check if retrieved context is relevant enough to answer.

        If all chunks have low similarity scores, the system should say
        "I don't have enough information" instead of hallucinating.

        Returns:
            - has_context: bool (enough relevant context found)
            - top_score: float (best chunk score)
            - relevant_count: int (chunks above threshold)
        """
        if not context_chunks:
            return {
                "has_context": False,
                "top_score": 0.0,
                "relevant_count": 0,
            }

        scores = [chunk.get("score", 0) for chunk in context_chunks]
        relevant = [s for s in scores if s >= min_score]

        return {
            "has_context": len(relevant) > 0,
            "top_score": max(scores) if scores else 0.0,
            "relevant_count": len(relevant),
        }
