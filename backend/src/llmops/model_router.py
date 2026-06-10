"""Model Router — Intelligent LLM selection with fallback.

Routes requests to the best available model based on:
1. User preference (if specified)
2. Model health (is it responding?)
3. Rate limit status (quota remaining?)
4. Fallback chain: Gemini → Groq → Ollama (local)

Key LLMOps feature: Your app NEVER goes down because one model is unavailable.
"""

import time
from dataclasses import dataclass, field
from enum import Enum

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from src.core.config import settings
from src.core.exceptions import AllModelsDownError


class ModelName(str, Enum):
    """Available models."""

    GEMINI = "gemini-2.0-flash"
    GROQ = "groq-llama3-70b"
    OLLAMA = "ollama-llama3-8b"


@dataclass
class ModelHealth:
    """Tracks health status of a model."""

    name: ModelName
    is_healthy: bool = True
    consecutive_failures: int = 0
    last_failure_time: float = 0.0
    total_requests: int = 0
    total_failures: int = 0
    avg_latency_ms: float = 0.0
    latencies: list[float] = field(default_factory=list)

    # Circuit breaker settings
    failure_threshold: int = 3  # Failures before marking unhealthy
    recovery_timeout: float = 60.0  # Seconds before retrying unhealthy model

    def record_success(self, latency_ms: float) -> None:
        """Record a successful request."""
        self.is_healthy = True
        self.consecutive_failures = 0
        self.total_requests += 1
        self.latencies.append(latency_ms)
        # Keep only last 50 latencies for rolling average
        if len(self.latencies) > 50:
            self.latencies = self.latencies[-50:]
        self.avg_latency_ms = sum(self.latencies) / len(self.latencies)

    def record_failure(self) -> None:
        """Record a failed request. Trips circuit breaker if threshold met."""
        self.consecutive_failures += 1
        self.total_failures += 1
        self.total_requests += 1
        self.last_failure_time = time.time()

        if self.consecutive_failures >= self.failure_threshold:
            self.is_healthy = False

    def should_retry(self) -> bool:
        """Check if enough time has passed to retry an unhealthy model."""
        if self.is_healthy:
            return True
        elapsed = time.time() - self.last_failure_time
        return elapsed >= self.recovery_timeout


# ----------------------------------------------------------
# MODEL ROUTER
# ----------------------------------------------------------


class ModelRouter:
    """Routes LLM requests with fallback and circuit breaking."""

    def __init__(self):
        # Fallback priority order
        self.priority = [ModelName.GEMINI, ModelName.GROQ]

        # Health tracking per model
        self.health: dict[ModelName, ModelHealth] = {
            ModelName.GEMINI: ModelHealth(name=ModelName.GEMINI),
            ModelName.GROQ: ModelHealth(name=ModelName.GROQ),
           
        }

    # ----------------------------------------------------------
    # Model factory
    # ----------------------------------------------------------

    def _get_llm(self, model: ModelName):
        """Create a LangChain LLM instance for the given model."""
        if model == ModelName.GEMINI:
            return ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                google_api_key=settings.GEMINI_API_KEY,
                temperature=0.1,
                max_output_tokens=1024,
            )
        elif model == ModelName.GROQ:
            return ChatGroq(
                model="llama-3.3-70b-versatile",
                groq_api_key=settings.GROQ_API_KEY,
                temperature=0.1,
                max_tokens=1024,
            )
        elif model == ModelName.OLLAMA:
            return ChatOllama(
                model="llama3:8b",
                base_url=settings.OLLAMA_BASE_URL,
                temperature=0.1,
                num_predict=1024,
            )
        else:
            raise ValueError(f"Unknown model: {model}")

    # ----------------------------------------------------------
    # Route request
    # ----------------------------------------------------------

    async def route(
        self,
        prompt: str,
        model_preference: str | None = None,
    ) -> tuple[str, ModelName, float]:
        """Route a prompt to the best available model.

        Args:
            prompt: The formatted prompt to send
            model_preference: Optional model name to prefer

        Returns:
            Tuple of (answer_text, model_used, latency_ms)

        Raises:
            AllModelsDownError: If all models are unavailable
        """
        # Build execution order
        order = self._get_execution_order(model_preference)

        last_error = None
        for model_name in order:
            health = self.health[model_name]

            # Skip unhealthy models (unless recovery timeout passed)
            if not health.should_retry():
                continue

            try:
                llm = self._get_llm(model_name)
                start = time.time()

                # LangChain invoke
                response = await llm.ainvoke(prompt)
                answer = response.content

                latency_ms = (time.time() - start) * 1000
                health.record_success(latency_ms)

                return answer, model_name, latency_ms

            except Exception as e:
                health.record_failure()
                last_error = e
                continue  # Try next model in fallback chain

        # All models failed
        raise AllModelsDownError(
            f"All models unavailable. Last error: {last_error}"
        )

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------

    def _get_execution_order(
        self, preference: str | None
    ) -> list[ModelName]:
        """Determine model execution order based on preference."""
        if preference:
            # Try to match preference to a model
            for model in ModelName:
                if preference.lower() in model.value.lower():
                    # Put preferred model first, keep others as fallback
                    order = [model] + [
                        m for m in self.priority if m != model
                    ]
                    return order

        return self.priority.copy()

    def get_status(self) -> list[dict]:
        """Get health status of all models (for admin dashboard)."""
        return [
            {
                "model": health.name.value,
                "is_healthy": health.is_healthy,
                "consecutive_failures": health.consecutive_failures,
                "total_requests": health.total_requests,
                "total_failures": health.total_failures,
                "avg_latency_ms": round(health.avg_latency_ms, 1),
                "should_retry": health.should_retry(),
            }
            for health in self.health.values()
        ]

    def reset_health(self, model: ModelName) -> None:
        """Manually reset a model's health (admin action)."""
        self.health[model] = ModelHealth(name=model)
