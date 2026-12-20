from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.routes import router
from app.config import get_settings
from app.database.session import get_engine
from app.database.tables import Base
from app.ml import policy_store
from app.services.deals import seed_creators
from app.services.llm import LLMError


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(get_engine())
    with Session(get_engine()) as db:
        seed_creators(db)
        policy_store.install_base(db)
        db.commit()
    yield


app = FastAPI(title="CreatorDeal AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Session-Id"],
)
app.include_router(router)


@app.exception_handler(LLMError)
def llm_unavailable(_: Request, error: LLMError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
