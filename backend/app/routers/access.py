from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from app.auth import require_access, verify_and_bind_code
from app.database import db_session

router = APIRouter(prefix="/api/access", tags=["access"])


class VerifyCodeRequest(BaseModel):
    code: str
    device_id: str


@router.post("/verify")
def verify_code(body: VerifyCodeRequest, request: Request):
    ua = request.headers.get("user-agent", "")
    return verify_and_bind_code(body.code, body.device_id, ua)


@router.get("/me")
def get_access_status(payload: dict = Depends(require_access)):
    with db_session() as conn:
        row = conn.execute(
            "SELECT code, note, max_devices, expires_at FROM access_codes WHERE code = ?",
            (payload["code"],),
        ).fetchone()
        devices_used = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM code_devices cd
            JOIN access_codes ac ON ac.id = cd.code_id
            WHERE ac.code = ?
            """,
            (payload["code"],),
        ).fetchone()["cnt"]
    return {
        "valid": True,
        "code": row["code"],
        "note": row["note"],
        "max_devices": row["max_devices"],
        "devices_used": devices_used,
        "expires_at": row["expires_at"],
    }
