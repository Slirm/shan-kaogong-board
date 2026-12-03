import json
import os
import tempfile
import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.auth import generate_random_code, require_admin
from app.config import TARGET_REGIONS
from app.database import db_session
from app.excel_parser import (
    STANDARD_FIELDS,
    detect_header_row,
    extract_remark_flags,
    parse_recruit_count,
    read_excel_sheets,
    suggest_header_mapping,
)
from app.scrapers import get_scraper_overview, run_scrape
from app.table_cleaner import import_cleaned_to_db

router = APIRouter(prefix="/api/admin", tags=["admin"])

# 临时内存缓存：保存最近上传待确认入库的 Excel 解析数据（单机管理后台轻量够用）
_UPLOAD_CACHE: Dict[str, dict] = {}
MAX_CACHE_ITEMS = 12


class BatchCodeRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=100)
    prefix: str = Field(default="KG", max_length=8)
    valid_days: int = Field(default=180, ge=1, le=1095)
    max_devices: int = Field(default=2, ge=1, le=20)
    note: str = ""


class ExcelCommitRequest(BaseModel):
    upload_id: str
    sheet_name: str
    header_row: int = 0
    mapping: Dict[str, str]
    region_code: str
    exam_year: int = 2027
    exam_type: str = "省考"
    replace_existing: bool = False


class AnnouncementCreateRequest(BaseModel):
    region_code: str
    exam_year: int = 2027
    exam_type: str = "省考"
    title: str
    source_url: str = ""
    apply_start: str = ""
    apply_end: str = ""
    exam_date: str = ""
    total_recruit: int = 0
    status: str = "报名中"
    published_at: str = ""


@router.post("/login")
def admin_login(_: bool = Depends(require_admin)):
    return {"ok": True}


@router.get("/codes")
def list_codes(_: bool = Depends(require_admin)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT ac.*,
                   (SELECT COUNT(*) FROM code_devices cd WHERE cd.code_id = ac.id) AS devices_used
            FROM access_codes ac
            ORDER BY ac.id DESC
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/codes/batch")
def create_codes_batch(body: BatchCodeRequest, _: bool = Depends(require_admin)):
    expires_at = (datetime.now() + timedelta(days=body.valid_days)).strftime("%Y-%m-%d %H:%M:%S")
    prefix = (body.prefix.strip().upper() or "KG")[:8]
    created = []
    with db_session() as conn:
        for _ in range(body.count):
            for _attempt in range(10):
                code = generate_random_code(prefix)
                exists = conn.execute("SELECT 1 FROM access_codes WHERE code = ?", (code,)).fetchone()
                if not exists:
                    conn.execute(
                        "INSERT INTO access_codes (code, note, max_devices, expires_at, is_active) VALUES (?, ?, ?, ?, 1)",
                        (code, body.note.strip(), body.max_devices, expires_at),
                    )
                    created.append(code)
                    break
    return {"created": created, "expires_at": expires_at}


@router.patch("/codes/{code_id}/toggle")
def toggle_code(code_id: int, _: bool = Depends(require_admin)):
    with db_session() as conn:
        row = conn.execute("SELECT id, is_active FROM access_codes WHERE id = ?", (code_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="卡密不存在")
        new_state = 0 if row["is_active"] else 1
        conn.execute("UPDATE access_codes SET is_active = ? WHERE id = ?", (new_state, code_id))
    return {"id": code_id, "is_active": new_state}


@router.delete("/codes/{code_id}/devices")
def clear_code_devices(code_id: int, _: bool = Depends(require_admin)):
    with db_session() as conn:
        conn.execute("DELETE FROM code_devices WHERE code_id = ?", (code_id,))
    return {"ok": True}


@router.post("/excel/preview")
async def preview_excel(file: UploadFile = File(...), _: bool = Depends(require_admin)):
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 或 .xls 格式的官方职位表")

    file_bytes = await file.read()
    try:
        sheets = read_excel_sheets(file_bytes, file.filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Excel 解析失败：{exc}")

    if not sheets:
        raise HTTPException(status_code=400, detail="文件中未检测到有效数据表")

    # 限制缓存大小
    if len(_UPLOAD_CACHE) >= MAX_CACHE_ITEMS:
        oldest_key = next(iter(_UPLOAD_CACHE))
        _UPLOAD_CACHE.pop(oldest_key, None)

    upload_id = uuid.uuid4().hex
    _UPLOAD_CACHE[upload_id] = {"filename": file.filename, "sheets": sheets}

    first_sheet_name = next(iter(sheets))
    rows = sheets[first_sheet_name]
    header_row = detect_header_row(rows)
    headers = rows[header_row]
    sample_rows = rows[header_row + 1 : header_row + 6]
    suggested_mapping, method = await suggest_header_mapping(headers, sample_rows)

    return {
        "upload_id": upload_id,
        "filename": file.filename,
        "sheet_names": list(sheets.keys()),
        "active_sheet": first_sheet_name,
        "header_row": header_row,
        "total_data_rows": max(0, len(rows) - header_row - 1),
        "headers": headers,
        "sample_rows": sample_rows,
        "suggested_mapping": suggested_mapping,
        "mapping_method": method,
        "standard_fields": [{"key": k, "label": label} for k, label in STANDARD_FIELDS],
    }


@router.get("/excel/sheet")
async def inspect_excel_sheet(upload_id: str, sheet_name: str, header_row: Optional[int] = None, _: bool = Depends(require_admin)):
    cached = _UPLOAD_CACHE.get(upload_id)
    if not cached or sheet_name not in cached["sheets"]:
        raise HTTPException(status_code=404, detail="上传缓存已过期，请重新上传文件")

    rows = cached["sheets"][sheet_name]
    h_row = detect_header_row(rows) if header_row is None else max(0, min(header_row, len(rows) - 1))
    headers = rows[h_row]
    sample_rows = rows[h_row + 1 : h_row + 6]
    suggested_mapping, method = await suggest_header_mapping(headers, sample_rows)

    return {
        "active_sheet": sheet_name,
        "header_row": h_row,
        "total_data_rows": max(0, len(rows) - h_row - 1),
        "headers": headers,
        "sample_rows": sample_rows,
        "suggested_mapping": suggested_mapping,
        "mapping_method": method,
    }


@router.post("/excel/commit")
def commit_excel(body: ExcelCommitRequest, _: bool = Depends(require_admin)):
    cached = _UPLOAD_CACHE.get(body.upload_id)
    if not cached or body.sheet_name not in cached["sheets"]:
        raise HTTPException(status_code=404, detail="上传缓存已过期，请重新上传文件")

    region_map = {r["code"]: r["name"] for r in TARGET_REGIONS}
    region_name = region_map.get(body.region_code, body.region_code)

    rows = cached["sheets"][body.sheet_name]
    if body.header_row >= len(rows):
        raise HTTPException(status_code=400, detail="表头行号超出范围")

    headers = rows[body.header_row]
    col_index = {h: idx for idx, h in enumerate(headers) if h}

    def get_val(row: list, field_key: str, default: str = "") -> str:
        col_name = body.mapping.get(field_key)
        if not col_name or col_name not in col_index:
            return default
        idx = col_index[col_name]
        val = row[idx].strip() if idx < len(row) else ""
        return val or default

    batch_id = f"{body.region_code}-{body.exam_year}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    records = []
    for row in rows[body.header_row + 1 :]:
        dept = get_val(row, "department")
        pos_name = get_val(row, "position_name")
        if not dept and not pos_name:
            continue
        remark = get_val(row, "remark")
        gender_req = get_val(row, "gender_req", "不限")
        hukou_req = get_val(row, "hukou_req", "不限")
        flags = json.dumps(extract_remark_flags(remark, gender_req, hukou_req), ensure_ascii=False)

        records.append((
            body.region_code,
            region_name,
            get_val(row, "city"),
            body.exam_year,
            body.exam_type,
            dept or "未注明单位",
            pos_name or "综合岗位",
            get_val(row, "position_code"),
            parse_recruit_count(get_val(row, "recruit_count", "1")),
            get_val(row, "education", "本科及以上"),
            get_val(row, "degree", "不限"),
            get_val(row, "major_raw", "不限"),
            get_val(row, "political_status", "不限"),
            get_val(row, "fresh_grad_req", "不限"),
            get_val(row, "work_exp_req", "不限"),
            hukou_req,
            gender_req,
            remark,
            flags,
            batch_id,
        ))

    if not records:
        raise HTTPException(status_code=400, detail="未能解析出有效岗位行，请检查表头行号与字段映射")

    with db_session() as conn:
        if body.replace_existing:
            conn.execute(
                "DELETE FROM positions WHERE region_code = ? AND exam_year = ? AND exam_type = ?",
                (body.region_code, body.exam_year, body.exam_type),
            )
        conn.executemany(
            """
            INSERT INTO positions
            (region_code, region_name, city, exam_year, exam_type,
             department, position_name, position_code, recruit_count, education, degree,
             major_raw, political_status, fresh_grad_req, work_exp_req, hukou_req,
             gender_req, remark, extracted_flags, source_batch)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            records,
        )

    return {"imported_count": len(records), "batch_id": batch_id, "region_name": region_name}


@router.post("/announcements")
def create_announcement(body: AnnouncementCreateRequest, _: bool = Depends(require_admin)):
    region_map = {r["code"]: r["name"] for r in TARGET_REGIONS}
    region_name = region_map.get(body.region_code, body.region_code)
    pub = body.published_at or datetime.now().strftime("%Y-%m-%d")
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO announcements
            (region_code, region_name, exam_year, exam_type, title, source_url,
             apply_start, apply_end, exam_date, total_recruit, status, published_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                body.region_code, region_name, body.exam_year, body.exam_type,
                body.title.strip(), body.source_url.strip(),
                body.apply_start.strip(), body.apply_end.strip(),
                body.exam_date.strip(), body.total_recruit, body.status.strip(), pub,
            ),
        )
    return {"id": cur.lastrowid, "ok": True}


@router.get("/scrapers/status")
def scraper_status(_: bool = Depends(require_admin)):
    return {
        "schedule": "每日 09:30 / 17:30 自动低频巡检",
        "sources": get_scraper_overview(),
    }


@router.post("/scrapers/run")
async def trigger_scrape(region_code: Optional[str] = None, _: bool = Depends(require_admin)):
    results = await run_scrape(region_code=region_code)
    return {
        "results": results,
        "total_inserted": sum(int(r.get("inserted_count", 0)) for r in results),
        "sources": get_scraper_overview(),
    }


@router.post("/serverless/export")
def export_serverless_json(_: bool = Depends(require_admin)):
    from export_serverless_data import export_serverless_bundle
    return export_serverless_bundle()


@router.post("/serverless/publish")
def publish_serverless_to_kv(_: bool = Depends(require_admin)):
    """一键将本地 SQLite 最新岗位与公告导出为分片 JSON，并直接上传同步到 Cloudflare KV。"""
    import subprocess
    from pathlib import Path
    from export_serverless_data import export_serverless_bundle

    summary = export_serverless_bundle()
    cf_dir = Path(__file__).resolve().parents[3] / "cloudflare"
    script_path = cf_dir / "scripts" / "upload-kv.mjs"
    if not script_path.exists():
        raise HTTPException(status_code=500, detail=f"未找到上传脚本：{script_path}")

    try:
        proc = subprocess.run(
            ["node", str(script_path)],
            cwd=str(cf_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="上传 Cloudflare KV 超时（超过 180 秒），请检查网络后重试")
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="未检测到 Node.js 环境，无法执行同步脚本")

    if proc.returncode != 0:
        err_tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        raise HTTPException(status_code=500, detail=f"上传 Cloudflare KV 失败：{err_tail}")

    return {
        "ok": True,
        "exported": summary,
        "message": (
            f"已成功同步 {summary['total_positions']} 条岗位与 {summary['total_announcements']} 条公告"
            f"（共 {summary['region_files']} 个分片）到公网 Cloudflare KV！"
        ),
    }


@router.post("/batch-import")
async def batch_import_package(
    file: UploadFile = File(...),
    region_code: str = Form(...),
    exam_year: int = Form(2027),
    exam_type: str = Form("省考"),
    replace_existing: bool = Form(True),
    _: bool = Depends(require_admin),
):
    """支持直接上传官网 .zip 压缩包或 .xls/.xlsx，自动解压合并清洗并核对人数后直灌看板。"""
    fname = file.filename or ""
    if not fname.lower().endswith((".zip", ".xls", ".xlsx")):
        raise HTTPException(status_code=400, detail="请上传 .zip 压缩包或 .xls / .xlsx 官方职位表")

    suffix = os.path.splitext(fname)[1].lower()
    content = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        res = import_cleaned_to_db(
            paths=[tmp_path],
            region_code=region_code,
            exam_year=exam_year,
            exam_type=exam_type,
            replace_existing=replace_existing,
        )
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not res.get("ok"):
        raise HTTPException(status_code=400, detail="未能从文件中解析出有效职位表，请确认包含官方职位列")
    return res
