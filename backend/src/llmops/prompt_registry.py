"""Prompt Registry — Version-controlled prompt management.

Key LLMOps feature: Change prompts without code changes.
- Store multiple versions of each prompt
- Activate/deactivate versions instantly
- A/B test prompts by traffic weight
- Track which prompt version generated each answer (for evaluation)

Why this matters:
- "Our RAG accuracy dropped 5% → which prompt change caused it?"
- "Let's test if a shorter prompt gives better answers"
- "Roll back to v3 immediately — v4 is hallucinating"
"""

import random

from src.core.models import Prompt


# ----------------------------------------------------------
# DEFAULT PROMPTS (used when DB is empty)
# ----------------------------------------------------------

DEFAULT_RAG_PROMPT = """You are a helpful assistant that answers questions based on the provided context.

CONTEXT:
{context}

QUESTION:
{question}

INSTRUCTIONS:
- Answer ONLY based on the context provided above
- If the context doesn't contain enough information, say "I don't have enough information to answer this question"
- Be concise and direct
- Cite which part of the context supports your answer

ANSWER:"""

DEFAULT_SYSTEM_PROMPT = """You are a precise, helpful RAG assistant. You answer questions using only the provided document context. Never make up information."""


class PromptRegistry:
    """Manages prompt versions and A/B testing."""

    def __init__(self):
        # In-memory fallback prompts (used if DB is empty)
        self.defaults = {
            "rag_answer": DEFAULT_RAG_PROMPT,
            "system": DEFAULT_SYSTEM_PROMPT,
        }

    # ----------------------------------------------------------
    # Get prompt (with A/B routing)
    # ----------------------------------------------------------

    def select_prompt(
        self,
        prompts: list[Prompt],
        name: str,
    ) -> tuple[str, int]:
        """Select which prompt version to use.

        Logic:
        1. If only one active prompt → use it
        2. If multiple active with weights → A/B test (weighted random)
        3. If no active prompts → use default

        Args:
            prompts: All prompt versions from DB (for this name)
            name: Prompt name to look for

        Returns:
            Tuple of (template_string, version_number)
        """
        # Filter to active prompts for this name
        active = [p for p in prompts if p.name == name and p.is_active]

        if not active:
            # No active prompts — use default
            template = self.defaults.get(name, DEFAULT_RAG_PROMPT)
            return template, 0  # version 0 = default

        if len(active) == 1:
            # Single active prompt — use it
            return active[0].template, active[0].version

        # Multiple active prompts — A/B test by weight
        return self._weighted_select(active)

    def _weighted_select(self, prompts: list[Prompt]) -> tuple[str, int]:
        """Select prompt based on traffic weights.

        Example:
            Prompt v3: weight=0.7 → gets 70% of traffic
            Prompt v4: weight=0.3 → gets 30% of traffic
        """
        total_weight = sum(p.weight for p in prompts)

        # If no weights set, distribute equally
        if total_weight == 0:
            selected = random.choice(prompts)
            return selected.template, selected.version

        # Weighted random selection
        rand = random.uniform(0, total_weight)
        cumulative = 0.0

        for prompt in prompts:
            cumulative += prompt.weight
            if rand <= cumulative:
                return prompt.template, prompt.version

        # Fallback (shouldn't reach here)
        last = prompts[-1]
        return last.template, last.version

    # ----------------------------------------------------------
    # Format prompt
    # ----------------------------------------------------------

    def format_prompt(
        self,
        template: str,
        question: str,
        context: str,
    ) -> str:
        """Fill in the prompt template with actual values.

        Args:
            template: The prompt template with {placeholders}
            question: User's question
            context: Retrieved context chunks joined as text

        Returns:
            Formatted prompt ready to send to LLM
        """
        try:
            return template.format(
                question=question,
                context=context,
            )
        except KeyError as e:
            raise ValueError(
                f"Prompt template contains unknown placeholder: {e}. "
                "Only {question} and {context} are supported."
            ) from e

    # ----------------------------------------------------------
    # Build context string
    # ----------------------------------------------------------

    def build_context_string(self, chunks: list[dict]) -> str:
        """Convert retrieved chunks into a formatted context string.

        Example output:
            [Source 1 - document.pdf, page 3]
            Machine learning is a subset of AI...

            [Source 2 - paper.pdf, page 7]
            RAG combines retrieval with generation...
        """
        if not chunks:
            return "No relevant context found."

        parts = []
        for i, chunk in enumerate(chunks, 1):
            metadata = chunk.get("metadata", {})
            filename = metadata.get("filename", "unknown")
            page = metadata.get("page", "?")
            text = chunk.get("text", "")

            parts.append(f"[Source {i} - {filename}, page {page}]\n{text}")

        return "\n\n".join(parts)
