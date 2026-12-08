import logging
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import get_current_user_id
from app.core.config import settings
from app.database.mongodb import db
from app.services.biometrics_service import (
    AudioInputError,
    BiometricEncryptionError,
    ModelUnavailableError,
    SpeakerModelMismatchError,
    create_speaker_embedding,
    encrypt_speaker_embedding,
    speaker_model_id,
    validate_embedding_encryption,
    verify_speaker_embedding,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/speakers", tags=["Speaker verification"])


async def _read_consented_audio(audio: UploadFile, consent: bool) -> bytes:
    if not consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit biometric consent is required.",
        )
    if audio.content_type and not audio.content_type.lower().startswith("audio/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload an audio file.",
        )

    data = await audio.read(settings.MAX_AUDIO_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The uploaded audio is empty.",
        )
    if len(data) > settings.MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="The audio file exceeds the upload size limit.",
        )
    return data


def _profile_id(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid speaker profile ID.",
        )
    return ObjectId(value)


@router.post("/enroll", status_code=status.HTTP_201_CREATED)
async def enroll_speaker(
    audio: UploadFile = File(...),
    consent: bool = Form(...),
    name: str = Form("My voice", max_length=100),
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    audio_data = await _read_consented_audio(audio, consent)
    try:
        validate_embedding_encryption()
        embedding = await run_in_threadpool(create_speaker_embedding, audio_data)
        encrypted = encrypt_speaker_embedding(embedding)
    except BiometricEncryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ModelUnavailableError as exc:
        logger.exception("Speaker embedding model unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Speaker enrollment is unavailable; no profile was created.",
        ) from exc
    except AudioInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    now = datetime.now(timezone.utc)
    try:
        inserted = await run_in_threadpool(
            db.speaker_profiles.insert_one,
            {
                "user_id": user_id,
                "name": name.strip() or "My voice",
                "encrypted_embedding": encrypted,
                "created_at": now,
                "consent_recorded_at": now,
                "model_id": speaker_model_id(),
            },
        )
    except Exception as exc:
        logger.exception("Could not save encrypted speaker profile")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Speaker profile could not be saved.",
        ) from exc

    return {
        "id": str(inserted.inserted_id),
        "name": name.strip() or "My voice",
        "created_at": now.isoformat(),
        "audio_stored": False,
        "embedding_encrypted": True,
    }


@router.get("")
def list_speaker_profiles(
    user_id: str = Depends(get_current_user_id),
) -> list[dict[str, Any]]:
    try:
        profiles = db.speaker_profiles.find(
            {"user_id": user_id},
            {"name": 1, "created_at": 1},
        ).sort("created_at", -1)
        return [
            {
                "id": str(profile["_id"]),
                "name": profile["name"],
                "created_at": profile["created_at"].isoformat(),
            }
            for profile in profiles
        ]
    except Exception as exc:
        logger.exception("Could not load speaker profiles")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Speaker profiles are temporarily unavailable.",
        ) from exc


@router.post("/{profile_id}/verify")
async def verify_speaker(
    profile_id: str,
    audio: UploadFile = File(...),
    consent: bool = Form(...),
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    audio_data = await _read_consented_audio(audio, consent)
    object_id = _profile_id(profile_id)
    try:
        profile = await run_in_threadpool(
            db.speaker_profiles.find_one,
            {"_id": object_id, "user_id": user_id},
            {"encrypted_embedding": 1, "model_id": 1},
        )
    except Exception as exc:
        logger.exception("Could not read speaker profile")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Speaker profile is temporarily unavailable.",
        ) from exc
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker profile not found.",
        )

    try:
        result = await run_in_threadpool(
            verify_speaker_embedding,
            audio_data,
            profile["encrypted_embedding"],
            profile.get("model_id"),
        )
        return result
    except ModelUnavailableError as exc:
        logger.exception("Speaker verification model unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Speaker verification is unavailable; no match was determined.",
        ) from exc
    except AudioInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except BiometricEncryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except SpeakerModelMismatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_speaker_profile(
    profile_id: str,
    user_id: str = Depends(get_current_user_id),
) -> None:
    try:
        result = db.speaker_profiles.delete_one(
            {"_id": _profile_id(profile_id), "user_id": user_id}
        )
    except Exception as exc:
        logger.exception("Could not delete speaker profile")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Speaker profile could not be deleted.",
        ) from exc
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker profile not found.",
        )