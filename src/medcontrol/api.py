"""Optional single-team, local FastAPI service for synthetic experiments."""
from collections.abc import Callable
from secrets import compare_digest, token_hex

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field

from .core.schemas import Experiment, Model, Name, Record
from .sdk import MedControl


class Plan(Record):
    dataset_id: Name
    bins: int = Field(default=10, ge=1, le=1000, strict=True)


class Evaluation(Record):
    experiment_id: Name


def create_app(tokens: dict[str, str], audit: Callable[[dict], None],
               limit: int = 1_000_000) -> FastAPI:
    """Supply bearer credentials externally and a local audit sink. Storage is ephemeral."""
    if not tokens or any(not t.strip() or r not in {"reader","researcher"} for t,r in tokens.items()):
        raise ValueError("invalid credential configuration")
    app = FastAPI(title="MedControl research API")
    datasets, models, plans, reports = {}, {}, {}, {}
    mc = MedControl()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        auth = request.headers.get("authorization","").encode()
        role = next((r for t,r in tokens.items() if compare_digest(auth, ("Bearer "+t).encode())), None)
        def finish(response):
            audit(dict(role=role, method=request.method, status=response.status_code,
                       route=getattr(request.scope.get("route"), "path", "unmatched")))
            return response
        if not role:
            return finish(JSONResponse({"detail":"authentication required"},401))
        if role == "reader" and request.method != "GET":
            return finish(JSONResponse({"detail":"researcher role required"},403))
        body = bytearray()
        async for part in request.stream():
            if len(body)+len(part) > limit:
                return finish(JSONResponse({"detail":"request too large"},413))
            body.extend(part)
        request._body = bytes(body)
        return finish(await call_next(request))

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail":"invalid request, check required fields and data types"},422)

    def put(store, value):
        if len(store) >= 100:
            raise HTTPException(429,"session storage full")
        key = token_hex(16)
        store[key] = value
        return {"id":key}

    def get(store, key):
        if key not in store:
            raise HTTPException(404,"unknown resource")
        return store[key]

    @app.post("/datasets")
    def dataset(data: Experiment):
        if sum(r.n_classes for r in data.rows)>200000 or len(data.manifest["models"])>12:
            raise HTTPException(422,"dataset exceeds evaluation limits")
        return put(datasets,data)

    @app.post("/models")
    def model(metadata: Model):
        return put(models,metadata)

    @app.post("/experiments")
    def plan(config: Plan):
        get(datasets,config.dataset_id)
        return put(plans,config)

    @app.get("/experiments/{id}")
    def details(id: str):
        return get(plans,id)

    @app.post("/evaluations")
    def evaluate(config: Evaluation):
        plan = get(plans,config.experiment_id)
        result = mc.evaluate(get(datasets,plan.dataset_id), bins=plan.bins)
        return put(reports,vars(result))

    @app.get("/reports/{id}")
    def report(id: str):
        return get(reports,id)

    return app
