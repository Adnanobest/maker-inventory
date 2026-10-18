from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from database import Base, engine
from routers import components, locations, projects, recognition


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensures SQLite/PostgreSQL tables exist on startup
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Maker Inventory API",
    version="1.0.0",
    description="Automated Hardware Inventory, Atomic BOM Engine, and CV Resistor Recognition",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api/v1"
app.include_router(locations.router, prefix=API_PREFIX)
app.include_router(components.router, prefix=API_PREFIX)
app.include_router(projects.router, prefix=API_PREFIX)
app.include_router(recognition.router, prefix=API_PREFIX)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "online","service": "Maker Inventory API" , "message": "Maker Inventory API is running"}