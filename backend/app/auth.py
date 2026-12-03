import base64
import hashlib
import hmac
import json
import secrets
import string
from datetime import datetime, timedelta
from typing import Dict, Optional
from fastapi import Header, HTTPException, Request
from app.config import ADMIN_TOKEN, SECRET_KEY
from app.database import db_session

_ADMIN_FAIL_TRACKER: Dict[str, dict] = {}
MAX_ADMIN_FAILS = 5
ADMIN_LOCK_MINUTES = 15


def _sign(payload_b64: str) -> str:
    return hmac.new(SECRET_KEY.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()


def create_access_token(code: str, device_id: str, expires_at: str) -> str:
    payload = {"code": code, "device_id": device_id, "expires_at": expires_at}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = _sign(payload_b64)
    return f"{payload_b64}.{sig}"


def verify_access_token(token: str) -> Optional[dict]:
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.split(".", 1)
        if not hmac.compare_digest(_sign(payload_b64), sig):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload_b64.encode("ascii")).decode("utf-8"))
        return data
    except Exception:
        return None


def generate_random_code(prefix: str = "KG") -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    part1 = "".join(secrets.choice(alphabet) for _ in range(4))
    part2 = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"{prefix}-{part1}-{part2}"


def verify_and_bind_code(code: str, device_id: str, user_agent: str = "") -> dict:
    clean_code = code.strip().upper()
    if not clean_code or not device_id:
        raise HTTPException(status_code=400, detail="请输入有效的激活码")

    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM access_codes WHERE UPPER(code) = ?", (clean_code,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="激活码不存在，请核对后重试")
        if not row["is_active"]:
            raise HTTPException(status_code=403, detail="该激活码已被停用")

        now = datetime.now()
        try:
            exp_dt = datetime.fromisoformat(row["expires_at"])
        except ValueError:
            exp_dt = now + timedelta(days=180)

        if now > exp_dt:
            raise HTTPException(status_code=403, detail=f"该激活码已于 {row['expires_at'][:10]} 过期")

        existing = conn.execute(
            "SELECT id FROM code_devices WHERE code_id = ? AND device_id = ?",
            (row["id"], device_id),
        ).fetchone()

        if existing:
            conn.execute(
                "UPDATE code_devices SET last_seen_at = datetime('now', 'localtime'), user_agent = ? WHERE id = ?",
                (user_agent[:200], existing["id"]),
            )
        else:
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM code_devices WHERE code_id = ?", (row["id"],)
            ).fetchone()
            if count_row["cnt"] >= row["max_devices"]:
                raise HTTPException(
                    status_code=403,
                    detail=f"该激活码已达到最大绑定设备数（{row['max_devices']}台），如需更换设备请联系管理员",
                )
            conn.execute(
                "INSERT INTO code_devices (code_id, device_id, user_agent) VALUES (?, ?, ?)",
                (row["id"], device_id, user_agent[:200]),
            )

        devices_used = conn.execute(
            "SELECT COUNT(*) AS cnt FROM code_devices WHERE code_id = ?", (row["id"],)
        ).fetchone()["cnt"]

        token = create_access_token(row["code"], device_id, row["expires_at"])
        return {
            "token": token,
            "code": row["code"],
            "expires_at": row["expires_at"],
            "max_devices": row["max_devices"],
            "devices_used": devices_used,
            "note": row["note"],
        }


def require_access(x_access_token: Optional[str] = Header(default=None)) -> dict:
    if not x_access_token:
        raise HTTPException(status_code=401, detail="请先输入激活码进入看板")
    payload = verify_access_token(x_access_token)
    if not payload:
        raise HTTPException(status_code=401, detail="登录状态无效，请重新输入激活码")

    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM access_codes WHERE code = ? AND is_active = 1",
            (payload["code"],),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="激活码已失效或被停用")
        if datetime.now() > datetime.fromisoformat(row["expires_at"]):
            raise HTTPException(status_code=403, detail="激活码已过期，请联系续费")
        dev = conn.execute(
            "SELECT id FROM code_devices WHERE code_id = ? AND device_id = ?",
            (row["id"], payload["device_id"]),
        ).fetchone()
        if not dev:
            raise HTTPException(status_code=401, detail="当前设备授权已移除，请重新验证")
    return payload


def require_admin(request: Request, x_admin_token: Optional[str] = Header(default=None)) -> bool:
    ip = request.client.host if request.client else "unknown"
    now = datetime.now()
    rec = _ADMIN_FAIL_TRACKER.get(ip)

    if rec and rec["until"] > now and rec["count"] >= MAX_ADMIN_FAILS:
        raise HTTPException(status_code=429, detail="口令连续输错次数过多，已暂时锁定 15 分钟，请稍后再试")

    if not x_admin_token or not hmac.compare_digest(x_admin_token, ADMIN_TOKEN):
        count = (rec["count"] + 1) if (rec and rec["until"] > now) else 1
        _ADMIN_FAIL_TRACKER[ip] = {"count": count, "until": now + timedelta(minutes=ADMIN_LOCK_MINUTES)}
        remain = MAX_ADMIN_FAILS - count
        if remain > 0:
            raise HTTPException(status_code=401, detail=f"管理员口令错误（还可尝试 {remain} 次）")
        raise HTTPException(status_code=429, detail="口令连续输错 5 次，已锁定 15 分钟")

    _ADMIN_FAIL_TRACKER.pop(ip, None)
    return True
