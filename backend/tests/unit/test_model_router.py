"""Unit tests for Model Router."""

import pytest

from src.core.exceptions import AllModelsDownError
from src.llmops.model_router import ModelHealth, ModelName, ModelRouter


class TestModelHealth:
    """Test circuit breaker health tracking."""

    def test_initial_state_healthy(self):
        health = ModelHealth(name=ModelName.GEMINI)
        assert health.is_healthy is True
        assert health.consecutive_failures == 0

    def test_single_failure_stays_healthy(self):
        health = ModelHealth(name=ModelName.GEMINI)
        health.record_failure()
        assert health.is_healthy is True
        assert health.consecutive_failures == 1

    def test_three_failures_trips_circuit(self):
        health = ModelHealth(name=ModelName.GEMINI)
        health.record_failure()
        health.record_failure()
        health.record_failure()
        assert health.is_healthy is False

    def test_success_resets_failures(self):
        health = ModelHealth(name=ModelName.GEMINI)
        health.record_failure()
        health.record_failure()
        health.record_success(100.0)
        assert health.is_healthy is True
        assert health.consecutive_failures == 0

    def test_latency_tracking(self):
        health = ModelHealth(name=ModelName.GEMINI)
        health.record_success(100.0)
        health.record_success(200.0)
        health.record_success(300.0)
        assert health.avg_latency_ms == 200.0


class TestModelRouter:
    """Test model routing logic."""

    def test_default_priority_order(self):
        router = ModelRouter()
        order = router._get_execution_order(None)
        assert order == [ModelName.GEMINI, ModelName.GROQ, ModelName.OLLAMA]

    def test_preference_reorders(self):
        router = ModelRouter()
        order = router._get_execution_order("groq")
        assert order[0] == ModelName.GROQ

    def test_get_status_returns_all_models(self):
        router = ModelRouter()
        status = router.get_status()
        assert len(status) == 3
        assert all("model" in s for s in status)
        assert all("is_healthy" in s for s in status)

    def test_reset_health(self):
        router = ModelRouter()
        router.health[ModelName.GEMINI].record_failure()
        router.health[ModelName.GEMINI].record_failure()
        router.health[ModelName.GEMINI].record_failure()
        assert router.health[ModelName.GEMINI].is_healthy is False

        router.reset_health(ModelName.GEMINI)
        assert router.health[ModelName.GEMINI].is_healthy is True
