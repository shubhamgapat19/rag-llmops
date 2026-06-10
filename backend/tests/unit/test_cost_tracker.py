"""Unit tests for Cost Tracker."""

import pytest

from src.llmops.cost_tracker import CostTracker, MODEL_PRICING
from src.llmops.model_router import ModelName


class TestCostCalculation:
    """Test cost calculation logic."""

    def test_gemini_cost_calculation(self):
        tracker = CostTracker.__new__(CostTracker)
        tracker.daily_budget_usd = 1.0

        cost = tracker.calculate_cost(
            model=ModelName.GEMINI,
            tokens_in=1000,
            tokens_out=200,
        )
        # (1000/1M * 0.075) + (200/1M * 0.30) = 0.000075 + 0.00006 = 0.000135
        assert cost == pytest.approx(0.000135, abs=0.000001)

    def test_ollama_is_free(self):
        tracker = CostTracker.__new__(CostTracker)
        tracker.daily_budget_usd = 1.0

        cost = tracker.calculate_cost(
            model=ModelName.OLLAMA,
            tokens_in=5000,
            tokens_out=1000,
        )
        assert cost == 0.0

    def test_groq_cost_calculation(self):
        tracker = CostTracker.__new__(CostTracker)
        tracker.daily_budget_usd = 1.0

        cost = tracker.calculate_cost(
            model=ModelName.GROQ,
            tokens_in=1000,
            tokens_out=200,
        )
        # (1000/1M * 0.59) + (200/1M * 0.79) = 0.00059 + 0.000158 = 0.000748
        assert cost == pytest.approx(0.000748, abs=0.000001)

    def test_estimate_cost(self):
        tracker = CostTracker.__new__(CostTracker)
        tracker.daily_budget_usd = 1.0

        # 2000 chars ≈ 500 tokens input
        estimated = tracker.estimate_cost(
            model=ModelName.GEMINI,
            prompt_length=2000,
            estimated_output=200,
        )
        assert estimated > 0
        assert estimated < 0.01  # Should be very cheap
