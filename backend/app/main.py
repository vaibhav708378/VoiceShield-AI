from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.database.mongodb import close_mongodb, db, initialize_mongodb
from app.api.routes.auth import router as auth_router
from app.realtime.websocket import router as websocket_router
from app.api.routes.audio import router as audio_router
from app.api.routes.speaker import router as speaker_router
from app.api.routes.realtime import router as realtime_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate()
    await run_in_threadpool(initialize_mongodb)
    try:
        yield
    finally:
        await run_in_threadpool(close_mongodb)


app = FastAPI(
    title="VoiceShield AI API",
    description="AI-powered voice deepfake and scam detection system",
    version="1.0.0",
    lifespan=lifespan,
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(audio_router)
app.include_router(speaker_router)
app.include_router(realtime_router)
app.include_router(websocket_router)


@app.get("/")
def home():
    return {
        "message": "VoiceShield AI Backend is Running!"
    }


@app.get("/health")
def health():
    try:
        db.command("ping")
        return {
            "status": "healthy",
            "database": "connected"
        }
    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "unavailable",
            },
        )