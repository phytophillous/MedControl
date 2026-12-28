"""Optional local FastAPI service for synthetic or licensed public experiments.

The trusted host provisions bearer grants. Team-scoped in-memory storage expires
on access; expiry cannot erase copies, exports or process memory. This service
does not provide production authentication or secure network transport.
"""
import json
import math
import time
from collections.abc import Callable
from secrets import compare_digest, token_hex
from threading import RLock
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field

from .core.schemas import Experiment, Model, Name, Record
from .evaluation import Submission, evaluate_submission
from .federated import RoundContract, aggregate_round
from .review import Feedback, POLICIES
from .review.workspace import Workspace
from .sdk import MedControl


Role = Literal["reader", "researcher", "reviewer"]
READ = ("reader", "researcher")
REVIEW = ("reviewer", "researcher")
WRITE = ("researcher",)


class TeamGrant(Record):
    team_id: Name
    role: Role


class Plan(Record):
    dataset_id: Name
    bins: int = Field(default=10, ge=1, le=1000, strict=True)


class Evaluation(Record):
    experiment_id: Name


class ReviewPlan(Record):
    dataset_id: Name
    label: Name
    agent: Name
    monitor: Name
    budget: Annotated[int, Field(strict=True, ge=0, le=10000)]
    policy: Name = "hybrid"
    seed: Annotated[int, Field(strict=True, ge=0, le=2**32-1)] = 0


class ReviewDecision(Record):
    revision: Annotated[int, Field(strict=True, ge=0)]
    decision: Feedback


class FederatedEvaluation(Record):
    contract: RoundContract
    payloads: tuple[Annotated[str, Field(strict=True)], ...] = Field(min_length=1, max_length=50)
    allow_partial: Annotated[bool, Field(strict=True)] = False


class _Storage:
    def __init__(self, capacity: int, retention: float, clock: Callable[[], float]):
        self.entries = {}
        self.capacity = capacity
        self.retention = retention
        self.clock = clock
        self.lock = RLock()

    def purge(self):
        now = self.clock()
        for key, (expires, _) in list(self.entries.items()):
            if expires <= now:
                del self.entries[key]

    def check_capacity(self):
        self.purge()
        if len(self.entries) >= self.capacity:
            raise HTTPException(429, "session storage full")

    def put(self, team: str, kind: str, value):
        self.check_capacity()
        key = token_hex(16)
        while (team, kind, key) in self.entries:
            key = token_hex(16)
        self.entries[team, kind, key] = (self.clock() + self.retention, value)
        return {"id": key}

    def get(self, team: str, kind: str, key: str):
        self.purge()
        entry = self.entries.get((team, kind, key))
        if entry is None:
            raise HTTPException(404, "unknown resource")
        return entry[1]


class _Guard:
    """Authenticate and bound actual ASGI request bytes before body parsing."""
    def __init__(self, app, grants, audit, limit):
        self.app = app
        self.grants = grants
        self.audit = audit
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = scope.get("headers", [])
        auth = [value for key, value in headers if key == b"authorization"]
        grant = (next((g for token, g in self.grants.items()
                       if compare_digest(auth[0], token)), None) if len(auth) == 1 else None)
        status = 500

        async def observed(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        async def denied(code, message):
            await JSONResponse({"detail": message}, code)(scope, receive, observed)

        try:
            if grant is None:
                return await denied(401, "authentication required")
            if grant.role == "reader" and scope["method"] != "GET":
                return await denied(403, "researcher role required")
            scope.setdefault("state", {})["grant"] = grant
            lengths = [value for key, value in headers if key == b"content-length"]
            if lengths:
                if len(lengths) != 1 or not lengths[0].isdigit():
                    return await denied(400, "invalid request")
                if len(lengths[0]) > 20 or int(lengths[0]) > self.limit:
                    return await denied(413, "request too large")
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                part = message.get("body", b"")
                if len(body) + len(part) > self.limit:
                    return await denied(413, "request too large")
                body.extend(part)
                if not message.get("more_body", False):
                    break
            replayed = False

            async def replay():
                nonlocal replayed
                if not replayed:
                    replayed = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()

            return await self.app(scope, replay, observed)
        finally:
            method = scope["method"]
            if method not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
                method = "other"
            self.audit(dict(role=grant.role if grant else None, method=method,
                            status=status, route=getattr(scope.get("route"), "path", "unmatched")))


def create_app(tokens: dict[str, str | TeamGrant], audit: Callable[[dict], None],
               limit: int = 1_000_000, *, retention: float = 3600,
               capacity: int = 100, clock: Callable[[], float] = time.monotonic) -> FastAPI:
    """Create a local service; legacy reader/researcher strings share one team.

    Capacity limits all stored resources across teams. Retention is fixed from
    creation, not extended by reads or feedback. Requests serialize mutable
    workspace operations and stored evaluations under one process-local lock.
    """
    if (type(limit) is not int or limit <= 0 or type(capacity) is not int or capacity <= 0
            or type(retention) not in (int, float) or not math.isfinite(retention) or retention <= 0):
        raise ValueError("invalid service limits")
    if not tokens or any(not isinstance(token, str) or not token.strip() for token in tokens):
        raise ValueError("invalid credential configuration")
    grants = {}
    for token, grant in tokens.items():
        if isinstance(grant, str):
            if grant not in READ:
                raise ValueError("invalid credential configuration")
            grant = TeamGrant(team_id="default", role=grant)
        grants[("Bearer " + token).encode()] = TeamGrant.model_validate(grant)
    app = FastAPI(title="MedControl research API")
    store = _Storage(capacity, retention, clock)
    app.add_middleware(_Guard, grants=grants, audit=audit, limit=limit)
    mc = MedControl()

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail": "invalid request, check required fields and data types"}, 422)

    @app.exception_handler(ValueError)
    @app.exception_handler(OverflowError)
    @app.exception_handler(RecursionError)
    async def invalid_input(request: Request, exc: Exception):
        return JSONResponse({"detail": "invalid evaluation or request"}, 422)

    def authorize(roles):
        def requirement(request: Request) -> str:
            grant = request.state.grant
            if grant.role not in roles:
                raise HTTPException(403, "role not authorized for this operation")
            return grant.team_id
        return requirement

    read_team = authorize(READ)
    write_team = authorize(WRITE)
    review_team = authorize(REVIEW)

    @app.post("/datasets")
    def dataset(data: Experiment, owner: str = Depends(write_team)):
        if sum(r.n_classes for r in data.rows) > 200000 or len({r.agent_id for r in data.rows}) > 12:
            raise HTTPException(422, "dataset exceeds evaluation limits")
        with store.lock:
            return store.put(owner, "dataset", data)

    @app.post("/models")
    def model(metadata: Model, owner: str = Depends(write_team)):
        with store.lock:
            return store.put(owner, "model", metadata)

    @app.post("/experiments")
    def plan(config: Plan, owner: str = Depends(write_team)):
        with store.lock:
            store.get(owner, "dataset", config.dataset_id)
            return store.put(owner, "plan", config)

    @app.get("/experiments/{id}")
    def details(id: str, owner: str = Depends(read_team)):
        with store.lock:
            return store.get(owner, "plan", id)

    @app.post("/evaluations")
    def evaluate(config: Evaluation, owner: str = Depends(write_team)):
        with store.lock:
            plan = store.get(owner, "plan", config.experiment_id)
            store.check_capacity()
            result = mc.evaluate(store.get(owner, "dataset", plan.dataset_id), bins=plan.bins)
            return store.put(owner, "report", vars(result))

    @app.get("/reports/{id}")
    def report(id: str, owner: str = Depends(read_team)):
        with store.lock:
            return store.get(owner, "report", id)

    @app.post("/federated/evaluations")
    def federated(config: FederatedEvaluation, owner: str = Depends(write_team)):
        if len(config.contract.expected_sites) > 50 or len(config.contract.class_mapping) > 1000:
            raise HTTPException(422, "round exceeds evaluation limits")
        with store.lock:
            store.check_capacity()
            result = aggregate_round(config.contract, config.payloads, allow_partial=config.allow_partial)
            if result.counts.union_cases > 100_000_000:
                raise HTTPException(422, "round exceeds evaluation limits")
            return store.put(owner, "report", result.model_dump(mode="json"))

    @app.post("/benchmarks/evaluations")
    def benchmark(config: Submission, owner: str = Depends(write_team)):
        # Bound both raw panel size and repeated policy work, including bootstrap.
        rows = len(config.development) + sum(len(batch) for batch in config.batches)
        if (rows > 10000 or len(config.budgets) > 20 or len(config.batches) > 50
                or rows * len(config.budgets) > 50000 or any(b > 2**31-1 for b in config.budgets)):
            raise HTTPException(422, "benchmark exceeds evaluation limits")
        with store.lock:
            store.check_capacity()
            return store.put(owner, "report", evaluate_submission(config))

    @app.post("/reviews")
    def create_review(config: ReviewPlan, owner: str = Depends(write_team)):
        if config.policy not in POLICIES or config.policy in ("correlation", "learned"):
            raise HTTPException(422, "unsupported review policy")
        with store.lock:
            data = store.get(owner, "dataset", config.dataset_id)
            store.check_capacity()
            # Review-only aliases and public signals. References never enter the
            # workspace; original predictions and stored dataset remain intact.
            aliases = {}
            used = {row.case_id for row in data.rows}
            rows = []
            for row in data.rows:
                if row.label == config.label and row.agent_id in (config.agent, config.monitor):
                    if row.case_id not in aliases:
                        alias = token_hex(16)
                        while alias in used:
                            alias = token_hex(16)
                        aliases[row.case_id] = alias
                        used.add(alias)
                    rows.append(row.model_copy(update={"case_id": aliases[row.case_id],
                                                       "reference_label": None}))
            public = Experiment(rows=tuple(rows))
            workspace = Workspace(public, config.label, config.agent, config.monitor,
                                  config.budget, config.policy, config.seed)
            return store.put(owner, "review", workspace)

    def history(workspace):
        decisions = json.loads(workspace.export())
        return {"revision": len(decisions), "feedback": decisions}

    @app.get("/reviews/{id}")
    def review_status(id: str, owner: str = Depends(review_team)):
        with store.lock:
            workspace = store.get(owner, "review", id)
            revision = history(workspace)["revision"]
            return {"revision": revision, "total": len(workspace.queue),
                    "remaining": len(workspace.queue) - revision}

    @app.get("/reviews/{id}/next")
    def next_case(id: str, owner: str = Depends(review_team)):
        with store.lock:
            workspace = store.get(owner, "review", id)
            item = workspace.next_case()
            return {"revision": history(workspace)["revision"], "item": item,
                    "n_classes": workspace.classes[item["key"]] if item else None}

    @app.get("/reviews/{id}/history")
    @app.get("/reviews/{id}/export")
    def review_history(id: str, owner: str = Depends(review_team)):
        with store.lock:
            return history(store.get(owner, "review", id))

    @app.post("/reviews/{id}/feedback")
    def feedback(id: str, config: ReviewDecision, owner: str = Depends(review_team)):
        with store.lock:
            workspace = store.get(owner, "review", id)
            revision = history(workspace)["revision"]
            current = workspace.next_case()
            if config.revision != revision or current is None or config.decision.key != current["key"]:
                raise HTTPException(409, "review decision is stale or already recorded")
            workspace.record(config.decision)
            return {"revision": revision + 1}

    return app
