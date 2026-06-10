"""Cost Tracker — Per-request and daily LLM cost calculation.

Tracks spending across all models:
- Calculates cost per request (based on token counts)
- Aggregates daily cost per model (for dashboard charts)
- Alerts if daily budget is exceeded

Why this matters:
- "We spent $47 on Gemini last week, but only $3 on Groq"
- "Cost per query dropped 40% after we enabled semantic caching"
- Every company running LLMs needs this visibility
"""

from src.core.config import settings
from src.llmops.model_router import ModelName
from src.repositories.metadata_repo import MetadataRepo


# ----------------------------------------------------------
# PRICING TABLE (per 1M tokens, as of 2024)
# ----------------------------------------------------------

# These are approximate — update when pricing changes
MODEL_PRICING = {
    ModelName.GEMINI: {
        "input_per_1m": 0.075,   # $0.075 per 1M input tokens
        "output_per_1m": 0.30,   # $0.30 per 1M output tokens
    },
    ModelName.GROQ: {
        "input_per_1m": 0.59,    # $0.59 per 1M input tokens
        "output_per_1m": 0.79,   # $0.79 per 1M output tokens
    },
    ModelName.OLLAMA: {
        "input_per_1m": 0.0,     # Free (local)
        "output_per_1m": 0.0,    # Free (local)
    },
}


class CostTracker:
    """Calculates and persists LLM usage costs."""

    def __init__(self, metadata_repo: MetadataRepo):
        self.metadata_repo = metadata_repo
        self.daily_budget_usd = settings.DAILY_BUDGET_USD

    # ----------------------------------------------------------
    # Calculate cost for a single request
    # ----------------------------------------------------------

    def calculate_cost(
        self,
        model: ModelName,
        tokens_in: int,
        tokens_out: int,
    ) -> float:
        """Calculate USD cost for a single LLM call.

        Args:
            model: Which model was used
            tokens_in: Input/prompt tokens
            tokens_out: Output/completion tokens

        Returns:
            Cost in USD (e.g., 0.000123)
        """
        pricing = MODEL_PRICING.get(model)
        if not pricing:
            return 0.0

        input_cost = (tokens_in / 1_000_000) * pricing["input_per_1m"]
        output_cost = (tokens_out / 1_000_000) * pricing["output_per_1m"]

        return round(input_cost + output_cost, 6)

    # ----------------------------------------------------------
    # Record cost to database
    # ----------------------------------------------------------

    async def record_cost(
        self,
        model: ModelName,
        tokens_in: int,
        tokens_out: int,
    ) -> float:
        """Calculate cost and persist to daily aggregation table.

        Returns:
            The calculated cost in USD
        """
        cost = self.calculate_cost(model, tokens_in, tokens_out)

        await self.metadata_repo.upsert_daily_cost(
            model=model.value,
            cost_usd=cost,
            tokens=tokens_in + tokens_out,
            requests=1,
        )

        return cost

    # ----------------------------------------------------------
    # Budget checking
    # ----------------------------------------------------------

    async def check_budget(self) -> dict:
        """Check if today's spending is within budget.

        Returns:
            Dict with budget status:
            - within_budget: bool
            - spent_today: float
            - budget: float
            - remaining: float
            - utilization_pct: float
        """
        # Get today's cost across all models
        cost_rows = await self.metadata_repo.get_cost_breakdown(days=1)
        spent_today = sum(row.total_cost_usd for row in cost_rows)

        remaining = max(0, self.daily_budget_usd - spent_today)
        utilization = (spent_today / self.daily_budget_usd * 100) if self.daily_budget_usd > 0 else 0

        return {
            "within_budget": spent_today <= self.daily_budget_usd,
            "spent_today_usd": round(spent_today, 4),
            "budget_usd": self.daily_budget_usd,
            "remaining_usd": round(remaining, 4),
            "utilization_pct": round(utilization, 1),
        }

    # ----------------------------------------------------------
    # Cost analytics
    # ----------------------------------------------------------

    async def get_cost_summary(self, days: int = 7) -> dict:
        """Get cost summary for the dashboard.

        Returns:
            - total_cost: Total spend over period
            - cost_per_model: Breakdown by model
            - cost_per_day: Daily totals
            - avg_cost_per_request: Average cost per query
        """
        cost_rows = await self.metadata_repo.get_cost_breakdown(days=days)

        # Aggregate by model
        cost_per_model: dict[str, float] = {}
        cost_per_day: dict[str, float] = {}
        total_requests = 0

        for row in cost_rows:
            # By model
            cost_per_model[row.model] = (
                cost_per_model.get(row.model, 0) + row.total_cost_usd
            )
            # By day
            day_str = str(row.date)
            cost_per_day[day_str] = (
                cost_per_day.get(day_str, 0) + row.total_cost_usd
            )
            total_requests += row.request_count

        total_cost = sum(cost_per_model.values())
        avg_per_request = (total_cost / total_requests) if total_requests > 0 else 0

        return {
            "total_cost_usd": round(total_cost, 4),
            "cost_per_model": {k: round(v, 4) for k, v in cost_per_model.items()},
            "cost_per_day": {k: round(v, 4) for k, v in cost_per_day.items()},
            "total_requests": total_requests,
            "avg_cost_per_request_usd": round(avg_per_request, 6),
            "period_days": days,
        }

    # ----------------------------------------------------------
    # Estimate cost (before making the call)
    # ----------------------------------------------------------

    def estimate_cost(
        self,
        model: ModelName,
        prompt_length: int,
        estimated_output: int = 200,
    ) -> float:
        """Estimate cost before making an LLM call.

        Useful for:
        - Deciding whether to use a cheaper model
        - Warning users about expensive queries

        Args:
            model: Target model
            prompt_length: Character count of prompt
            estimated_output: Expected output tokens (default 200)

        Returns:
            Estimated cost in USD
        """
        # Rough estimate: 4 chars ≈ 1 token (English text)
        estimated_input_tokens = prompt_length // 4
        return self.calculate_cost(model, estimated_input_tokens, estimated_output)
