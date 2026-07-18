import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import close_resources, create_resources
from app.routers import drugs, health


settings = get_settings()
STATIC_DIR = Path(__file__).parent / "static"
logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.resources = await create_resources(settings)
    try:
        yield
    finally:
        await close_resources(app.state.resources)


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "ATC kodu ve etkin madde tabanlı ilaç arama, muadil bulma ve "
        "ilaç-ilaç etkileşimi sorgulama API'si. Klinik karar yerine geçmez."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=settings.cors_origin_list != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health.router)
app.include_router(drugs.router, prefix=settings.api_prefix, tags=["medicines"])
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False, response_class=FileResponse)
async def root() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
