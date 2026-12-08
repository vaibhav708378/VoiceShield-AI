import logging
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import get_current_user_id
from app.core.config import settings
from app.database.mongodb import db
from app.services.analysis_service import (
    AudioInputError,
    ModelUnavailableError,
    analyze_recording,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Audio analysis"])


def _serialize_history(document: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(document["_id"]),
        "created_at": document["created_at"].isoformat(),
        "signals": document["signals"],
        "risk": document["risk"],
        "audio": document["audio"],
    }


def _history_document(
    result: dict[str, Any],
    user_id: str,
    created_at: datetime,
) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "created_at": created_at,
        "signals": {
            name: {
                key: value
                for key, value in signal.items()
                if key != "transcript"
            }
            for name, signal in result["signals"].items()
        },
        "risk": result["risk"],
        "audio": result["signals"]["deepfake"]["audio"],
        "consent_recorded": created_at,
    }


@router.post("/analyze")
async def analyze_audio(
    audio: UploadFile = File(...),
    consent: bool = Form(...),
    save_history: bool = Form(False),
    include_scam_analysis: bool = Form(False),
    speaker_profile_id: str | None = Form(None),
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    if not consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit consent is required before audio processing.",
        )

    content_type = (audio.content_type or "").lower()
    if not content_type.startswith("audio/") and content_type not in {
        "application/octet-stream",
    }:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload an audio file.",
        )

    audio_data = await audio.read(settings.MAX_AUDIO_UPLOAD_BYTES + 1)
    if not audio_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The uploaded audio is empty.",
        )
    if len(audio_data) > settings.MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="The audio file exceeds the upload size limit.",
        )

    encrypted_speaker_embedding = None
    embedding_model_id = None
    if speaker_profile_id:
        if not ObjectId.is_valid(speaker_profile_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid speaker profile ID.",
            )
        try:
            profile = await run_in_threadpool(
                db.speaker_profiles.find_one,
                {
                    "_id": ObjectId(speaker_profile_id),
                    "user_id": user_id,
                },
                {"encrypted_embedding": 1, "model_id": 1},
            )
        except Exception as exc:
            logger.exception("Could not load speaker profile")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Speaker profile is temporarily unavailable.",
            ) from exc
        if profile is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Speaker profile not found.",
            )
        encrypted_speaker_embedding = profile["encrypted_embedding"]
        embedding_model_id = profile.get("model_id")

    try:
        result = await run_in_threadpool(
            analyze_recording,
            audio_data,
            include_scam_analysis,
            encrypted_speaker_embedding,
            embedding_model_id,
        )
    except AudioInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except ModelUnavailableError as exc:
        logger.exception("Deepfake model unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The analysis model is unavailable; no result was generated.",
        ) from exc

    result["history_saved"] = False
    if save_history:
        now = datetime.now(timezone.utc)
        document = _history_document(result, user_id, now)
        try:
            inserted = await run_in_threadpool(
                db.analysis_history.insert_one,
                document,
            )
        except Exception as exc:
            logger.exception("Could not save opted-in analysis history")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Analysis completed, but history could not be saved.",
            ) from exc
        result["analysis_id"] = str(inserted.inserted_id)
        result["history_saved"] = True

    return result


@router.get("/analysis/history")
def get_analysis_history(
    user_id: str = Depends(get_current_user_id),
) -> list[dict[str, Any]]:
    try:
        documents = db.analysis_history.find(
            {"user_id": user_id},
            {
                "signals": 1,
                "risk": 1,
                "audio": 1,
                "created_at": 1,
            },
        ).sort("created_at", -1).limit(100)
        return [_serialize_history(document) for document in documents]
    except Exception as exc:
        logger.exception("Could not read analysis history")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analysis history is temporarily unavailable.",
        ) from exc


@router.get("/alerts")
def get_security_alerts(
    user_id: str = Depends(get_current_user_id),
) -> list[dict[str, Any]]:
    try:
        documents = db.analysis_history.find(
            {
                "user_id": user_id,
                "risk.risk_level": {"$in": ["high", "medium"]},
            },
            {"risk": 1, "signals.deepfake": 1, "created_at": 1},
        ).sort("created_at", -1).limit(50)
        return [
            {
                "id": str(document["_id"]),
                "created_at": document["created_at"].isoformat(),
                "risk_level": document["risk"]["risk_level"],
                "deepfake_label": document["signals"]["deepfake"].get("label"),
            }
            for document in documents
        ]
    except Exception as exc:
        logger.exception("Could not read security alerts")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Security alerts are temporarily unavailable.",
        ) from exc


@router.delete("/analysis/history", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis_history(
    user_id: str = Depends(get_current_user_id),
) -> None:
    try:
        db.analysis_history.delete_many({"user_id": user_id})
    except Exception as exc:
        logger.exception("Could not delete analysis history")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analysis history could not be deleted.",
        ) from exc