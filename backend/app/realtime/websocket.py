import asyncio
import json
import logging
import time

import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.services.analysis_service import (
    AudioInputError,
    ModelUnavailableError,
    analyze_stream_window,
)
from app.services.realtime_auth import consume_realtime_ticket

router = APIRouter()
logger = logging.getLogger(__name__)
TARGET_SAMPLE_RATES = {8_000, 16_000, 22_050, 32_000, 44_100, 48_000}
WINDOW_SECONDS = 3
MAX_STREAM_SECONDS = 300
MAX_STREAM_CHUNK_BYTES = 64 * 1024
START_MESSAGE_TIMEOUT_SECONDS = 10
IDLE_TIMEOUT_SECONDS = 30


@router.websocket("/ws/audio")
async def audio_websocket(websocket: WebSocket):
    subprotocols = websocket.scope.get("subprotocols", [])
    ticket = (
        subprotocols[1]
        if len(subprotocols) == 2 and subprotocols[0] == "voiceshield"
        else ""
    )
    try:
        user_id = consume_realtime_ticket(ticket)
    except Exception:
        logger.exception("Could not validate a real-time connection ticket")
        await websocket.close(code=1011, reason="Authentication is temporarily unavailable.")
        return
    if user_id is None:
        await websocket.close(code=1008, reason="Authentication required.")
        return
    websocket.scope["state"]["user_id"] = user_id
    await websocket.accept(subprotocol="voiceshield")

    try:
        start = json.loads(
            await asyncio.wait_for(
                websocket.receive_text(),
                timeout=START_MESSAGE_TIMEOUT_SECONDS,
            )
        )
    except WebSocketDisconnect:
        return
    except asyncio.TimeoutError:
        await websocket.close(code=1008, reason="Stream start timed out.")
        return
    except (ValueError, RuntimeError):
        await websocket.close(code=1008, reason="Invalid stream start message.")
        return

    sample_rate = start.get("sample_rate") if isinstance(start, dict) else None
    if (
        not isinstance(start, dict)
        or start.get("type") != "start"
        or start.get("consent") is not True
        or start.get("format") != "pcm_s16le"
        or type(sample_rate) is not int
        or sample_rate not in TARGET_SAMPLE_RATES
    ):
        await websocket.send_json(
            {
                "type": "error",
                "code": "invalid_stream_start",
                "message": "A valid audio format and explicit consent are required.",
            }
        )
        await websocket.close(code=1008, reason="Invalid stream start.")
        return

    window_bytes = sample_rate * WINDOW_SECONDS * 2
    pending = bytearray()
    received_samples = 0
    window_index = 0
    stream_started_at = time.monotonic()
    await websocket.send_json(
        {
            "type": "started",
            "sample_rate": sample_rate,
            "window_seconds": WINDOW_SECONDS,
            "retention": "audio_not_stored",
        }
    )

    async def process_window(window: bytes) -> bool:
        nonlocal window_index
        samples = np.frombuffer(window, dtype="<i2").astype(np.float32) / 32768.0
        try:
            result = await run_in_threadpool(
                analyze_stream_window,
                samples,
                sample_rate,
            )
        except AudioInputError:
            await websocket.send_json(
                {
                    "type": "error",
                    "code": "invalid_audio_window",
                    "message": "The received audio window could not be decoded.",
                }
            )
            return False
        except ModelUnavailableError:
            await websocket.send_json(
                {
                    "type": "error",
                    "code": "model_unavailable",
                    "message": "The deepfake model is unavailable; no result was produced.",
                }
            )
            return False

        window_index += 1
        await websocket.send_json(
            {
                "type": "analysis",
                "window": window_index,
                "signals": result["signals"],
                "risk": result["risk"],
            }
        )
        return True

    try:
        while True:
            try:
                message = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=IDLE_TIMEOUT_SECONDS,
                )
            except asyncio.TimeoutError:
                await websocket.close(code=1001, reason="Stream idle timeout.")
                return
            if message["type"] == "websocket.disconnect":
                return

            if message.get("text") is not None:
                try:
                    command = json.loads(message["text"])
                except json.JSONDecodeError:
                    await websocket.close(code=1003, reason="Invalid control message.")
                    return

                if command == {"type": "finish"}:
                    if len(pending) >= int(sample_rate * 0.25) * 2:
                        if not await process_window(bytes(pending)):
                            await websocket.close(
                                code=1011,
                                reason="Audio analysis failed.",
                            )
                            return
                    elif pending:
                        await websocket.send_json(
                            {
                                "type": "notice",
                                "message": "The final partial window was too short to analyze.",
                            }
                        )
                    await websocket.send_json(
                        {
                            "type": "complete",
                            "windows_analyzed": window_index,
                            "retention": "audio_not_stored",
                        }
                    )
                    await websocket.close(code=1000)
                    return

                await websocket.close(code=1003, reason="Unsupported control message.")
                return

            chunk = message.get("bytes")
            if chunk is None or not chunk:
                continue
            if time.monotonic() - stream_started_at > MAX_STREAM_SECONDS:
                await websocket.close(code=1009, reason="Stream duration limit reached.")
                return
            if len(chunk) > MAX_STREAM_CHUNK_BYTES or len(chunk) % 2:
                await websocket.close(code=1009, reason="Invalid audio chunk size.")
                return

            received_samples += len(chunk) // 2
            if received_samples > sample_rate * MAX_STREAM_SECONDS:
                await websocket.close(code=1009, reason="Stream duration limit reached.")
                return
            pending.extend(chunk)
            while len(pending) >= window_bytes:
                window = bytes(pending[:window_bytes])
                del pending[:window_bytes]
                if not await process_window(window):
                    await websocket.close(code=1011, reason="Audio analysis failed.")
                    return
    except WebSocketDisconnect:
        return
