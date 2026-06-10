"""Unit tests for Prompt Registry."""

import pytest
from unittest.mock import MagicMock

from src.llmops.prompt_registry import PromptRegistry, DEFAULT_RAG_PROMPT


@pytest.fixture
def registry():
    return PromptRegistry()


class TestPromptSelection:
    """Test prompt selection logic."""

    def test_no_active_prompts_uses_default(self, registry):
        template, version = registry.select_prompt([], "rag_answer")
        assert template == DEFAULT_RAG_PROMPT
        assert version == 0

    def test_single_active_prompt_selected(self, registry):
        prompt = MagicMock()
        prompt.name = "rag_answer"
        prompt.is_active = True
        prompt.template = "Custom template {question} {context}"
        prompt.version = 3

        template, version = registry.select_prompt([prompt], "rag_answer")
        assert template == "Custom template {question} {context}"
        assert version == 3

    def test_inactive_prompts_ignored(self, registry):
        prompt = MagicMock()
        prompt.name = "rag_answer"
        prompt.is_active = False
        prompt.template = "Inactive template"
        prompt.version = 2

        template, version = registry.select_prompt([prompt], "rag_answer")
        assert template == DEFAULT_RAG_PROMPT  # Falls back to default
        assert version == 0


class TestPromptFormatting:
    """Test prompt template formatting."""

    def test_format_prompt(self, registry):
        template = "Question: {question}\nContext: {context}\nAnswer:"
        result = registry.format_prompt(
            template=template,
            question="What is RAG?",
            context="RAG is retrieval augmented generation.",
        )
        assert "What is RAG?" in result
        assert "RAG is retrieval augmented generation." in result

    def test_build_context_string_empty(self, registry):
        result = registry.build_context_string([])
        assert result == "No relevant context found."

    def test_build_context_string_with_chunks(self, registry):
        chunks = [
            {
                "text": "Machine learning is...",
                "metadata": {"filename": "paper.pdf", "page": 3},
            },
            {
                "text": "Deep learning uses...",
                "metadata": {"filename": "book.pdf", "page": 7},
            },
        ]
        result = registry.build_context_string(chunks)
        assert "[Source 1 - paper.pdf, page 3]" in result
        assert "Machine learning is..." in result
        assert "[Source 2 - book.pdf, page 7]" in result
