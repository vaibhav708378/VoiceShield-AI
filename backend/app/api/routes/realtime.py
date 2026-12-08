from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_current_user_id
from app.services.realtime_auth import create_realtime_ticket

router = APIRouter(prefix="/api/realtime", tags=["Real-time audio"])


@router.post("/ticket")
def issue_realtime_ticket(
    user_id: str = Depends(get_current_user_id),
) -> dict[str, str | int]:
    try:
        ticket = create_realtime_ticket(user_id)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Real-time connections are temporarily unavailable.",
        ) from exc
    return {"ticket": ticket, "expires_in_seconds": 45}
