from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.plans.models import Plan, PlanRequest

PLAN_TTL_MINUTES = 30


class StoredPlan:
    def __init__(self, request: PlanRequest, plan: Plan) -> None:
        self.request = request
        self.plan = plan
        self.expires_at = datetime.now(UTC) + timedelta(minutes=PLAN_TTL_MINUTES)


class PlanStore:
    def __init__(self) -> None:
        self._plans: dict[str, StoredPlan] = {}

    def create(self, request: PlanRequest, plan: Plan) -> tuple[str, StoredPlan]:
        self.purge_expired()
        plan_id = str(uuid4())
        stored = StoredPlan(request, plan)
        self._plans[plan_id] = stored
        return plan_id, stored

    def get(self, plan_id: str) -> StoredPlan | None:
        self.purge_expired()
        stored = self._plans.get(plan_id)
        if stored is None:
            return None
        if stored.expires_at <= datetime.now(UTC):
            del self._plans[plan_id]
            return None
        return stored

    def purge_expired(self) -> None:
        now = datetime.now(UTC)
        expired = [
            plan_id
            for plan_id, stored in self._plans.items()
            if stored.expires_at <= now
        ]
        for plan_id in expired:
            del self._plans[plan_id]
