"""Point d'entrée de l'API : uvicorn app.main:app --reload (depuis backend/)."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .config import RACINE
from .db import Base, SessionLocal, engine
from .seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="AgriPrécision — API", version="0.1.0 (S1 mi-parcours)", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/api/sante")
def sante():
    return {"statut": "ok"}


# En local sans Docker : sert aussi le tableau de bord compilé (frontend/dist) sur le même port
DIST = RACINE / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{chemin:path}", include_in_schema=False)
    def spa(chemin: str):
        f = DIST / chemin
        return FileResponse(f if chemin and f.is_file() else DIST / "index.html")
