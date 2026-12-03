from typing import Dict, List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import require_access
from app.config import TARGET_REGIONS
from app.database import db_session
from app.majors import MAJOR_TAXONOMY, is_unlimited_major_for_education
from app.matcher import evaluate_position

router = APIRouter(prefix="/api", tags=["positions"])


class UserProfile(BaseModel):
    education: str = ""
    major: str = ""
    political_status: str = ""
    fresh_grad: str = ""
    work_exp: str = ""
    hukou: str = ""
    gender: str = ""
    certs: str = ""


class PositionSearchRequest(BaseModel):
    exam_year: Optional[int] = None
    regions: List[str] = Field(default_factory=list)
    cities: List[str] = Field(default_factory=list)
    exam_category: str = ""
    min_recruit: int = 1
    keyword: str = ""
    match_filter: str = "all"  # all | matched | review | unmatched
    only_unlimited_major: bool = False
    sort_by: str = "recruit_desc"  # recruit_desc | default
    page: int = 1
    page_size: int = 30
    export_all: bool = False
    profile: UserProfile = Field(default_factory=UserProfile)


def _infer_scope_note(region_code: str, position_count: int) -> str:
    if region_code == "shandong" and position_count < 1000:
        return "省级机关"
    if region_code == "shanghai":
        return "全市"
    if region_code == "guokao":
        return "全国"
    return "全省"


@router.get("/regions")
def list_regions(exam_year: Optional[int] = None, _: dict = Depends(require_access)):
    with db_session() as conn:
        year_rows = conn.execute(
            "SELECT DISTINCT exam_year FROM positions WHERE exam_year IS NOT NULL ORDER BY exam_year DESC"
        ).fetchall()
        available_years = [int(r["exam_year"]) for r in year_rows]
        default_year = available_years[0] if available_years else 2027

        stats_rows = conn.execute(
            """
            SELECT region_code, exam_year, COUNT(*) AS position_count, COALESCE(SUM(recruit_count), 0) AS recruit_total
            FROM positions
            GROUP BY region_code, exam_year
            """
        ).fetchall()
        city_rows = conn.execute(
            """
            SELECT region_code, exam_year, COALESCE(NULLIF(TRIM(city), ''), '省直/未注明') AS city_name, COUNT(*) AS position_count
            FROM positions
            GROUP BY region_code, exam_year, city_name
            ORDER BY position_count DESC, city_name ASC
            """
        ).fetchall()
        cat_rows = conn.execute(
            """
            SELECT region_code, exam_year, TRIM(exam_category) AS cat_name, COUNT(*) AS position_count
            FROM positions
            WHERE exam_category IS NOT NULL AND TRIM(exam_category) != ''
            GROUP BY region_code, exam_year, cat_name
            ORDER BY position_count DESC, cat_name ASC
            """
        ).fetchall()

    years_map: Dict[str, Dict[str, dict]] = {}
    for r in stats_rows:
        rc = r["region_code"]
        yk = str(r["exam_year"])
        years_map.setdefault(rc, {})[yk] = {
            "position_count": int(r["position_count"]),
            "recruit_total": int(r["recruit_total"]),
            "cities": [],
            "exam_categories": [],
        }

    for cr in city_rows:
        rc = cr["region_code"]
        yk = str(cr["exam_year"])
        if rc in years_map and yk in years_map[rc]:
            years_map[rc][yk]["cities"].append({
                "name": cr["city_name"],
                "position_count": int(cr["position_count"]),
            })

    for cat in cat_rows:
        rc = cat["region_code"]
        yk = str(cat["exam_year"])
        if rc in years_map and yk in years_map[rc]:
            years_map[rc][yk]["exam_categories"].append({
                "name": cat["cat_name"],
                "position_count": int(cat["position_count"]),
            })

    for rc, ym in years_map.items():
        for yk, meta in ym.items():
            meta["scope_note"] = _infer_scope_note(rc, meta["position_count"])

    result = []
    for reg in TARGET_REGIONS:
        rc = reg["code"]
        ym = years_map.get(rc, {})
        if exam_year is not None:
            cur = ym.get(str(exam_year), {"position_count": 0, "recruit_total": 0, "cities": [], "exam_categories": [], "scope_note": ""})
            pos_cnt = cur["position_count"]
            rec_tot = cur["recruit_total"]
            cities = cur["cities"]
            cats = cur["exam_categories"]
        else:
            pos_cnt = sum(m["position_count"] for m in ym.values())
            rec_tot = sum(m["recruit_total"] for m in ym.values())
            city_agg: Dict[str, int] = {}
            cat_agg: Dict[str, int] = {}
            for m in ym.values():
                for c in m["cities"]:
                    city_agg[c["name"]] = city_agg.get(c["name"], 0) + c["position_count"]
                for ct in m["exam_categories"]:
                    cat_agg[ct["name"]] = cat_agg.get(ct["name"], 0) + ct["position_count"]
            cities = [{"name": k, "position_count": v} for k, v in sorted(city_agg.items(), key=lambda kv: (-kv[1], kv[0]))]
            cats = [{"name": k, "position_count": v} for k, v in sorted(cat_agg.items(), key=lambda kv: (-kv[1], kv[0]))]

        result.append({
            **reg,
            "position_count": pos_cnt,
            "recruit_total": rec_tot,
            "cities": cities,
            "exam_categories": cats,
            "years_meta": ym,
        })
    return {
        "regions": result,
        "available_years": available_years,
        "default_year": default_year,
    }


@router.get("/majors/suggestions")
def list_major_suggestions(_: dict = Depends(require_access)):
    majors = set()
    for cat, info in MAJOR_TAXONOMY.items():
        majors.add(cat)
        for m in info["majors"]:
            majors.add(m)
    return {"majors": sorted(majors)}


@router.get("/announcements")
def list_announcements(region_code: Optional[str] = None, _: dict = Depends(require_access)):
    with db_session() as conn:
        if region_code:
            rows = conn.execute(
                "SELECT * FROM announcements WHERE region_code = ? ORDER BY published_at DESC, id DESC",
                (region_code,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM announcements ORDER BY published_at DESC, id DESC"
            ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/positions/search")
def search_positions(body: PositionSearchRequest, _: dict = Depends(require_access)):
    where = ["1=1"]
    params: list = []

    if body.exam_year is not None:
        where.append("exam_year = ?")
        params.append(body.exam_year)

    if body.regions:
        placeholders = ",".join("?" for _ in body.regions)
        where.append(f"region_code IN ({placeholders})")
        params.extend(body.regions)

    if body.cities:
        city_clauses = []
        for c in body.cities:
            if c == "省直/未注明":
                city_clauses.append("(city IS NULL OR TRIM(city) = '' OR city = '省直/未注明')")
            else:
                city_clauses.append("TRIM(city) = ?")
                params.append(c)
        if city_clauses:
            where.append(f"({' OR '.join(city_clauses)})")

    cat = body.exam_category.strip()
    if cat:
        where.append("TRIM(exam_category) = ?")
        params.append(cat)

    if body.min_recruit and body.min_recruit > 1:
        where.append("recruit_count >= ?")
        params.append(body.min_recruit)

    kw = body.keyword.strip()
    if kw:
        like = f"%{kw}%"
        where.append(
            "(department LIKE ? OR position_name LIKE ? OR city LIKE ? OR major_raw LIKE ? OR remark LIKE ? OR position_code LIKE ? OR area_code LIKE ? OR exam_category LIKE ?)"
        )
        params.extend([like, like, like, like, like, like, like, like])

    if body.only_unlimited_major:
        where.append("(major_raw LIKE '%不限%' OR major_raw = '')")

    sql = f"SELECT * FROM positions WHERE {' AND '.join(where)} ORDER BY id ASC"
    with db_session() as conn:
        raw_rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

    if body.only_unlimited_major:
        raw_rows = [
            r for r in raw_rows
            if is_unlimited_major_for_education(r.get("major_raw", ""), body.profile.education)
        ]

    profile_dict = body.profile.model_dump()
    evaluated = [evaluate_position(r, profile_dict) for r in raw_rows]

    summary = {
        "total": len(evaluated),
        "matched": sum(1 for x in evaluated if x["match_status"] == "matched"),
        "review": sum(1 for x in evaluated if x["match_status"] == "review"),
        "unmatched": sum(1 for x in evaluated if x["match_status"] == "unmatched"),
    }

    if body.match_filter in ("matched", "review", "unmatched"):
        filtered = [x for x in evaluated if x["match_status"] == body.match_filter]
    else:
        filtered = evaluated

    # 排序：默认优先把“完全符合”放前面，其次“存疑待核对”，再按招录人数降序
    status_order = {"matched": 0, "review": 1, "all": 2, "unmatched": 3}
    if body.sort_by == "recruit_desc":
        filtered.sort(key=lambda x: (status_order.get(x["match_status"], 2), -int(x.get("recruit_count") or 0)))
    else:
        filtered.sort(key=lambda x: (status_order.get(x["match_status"], 2), x["id"]))

    if body.export_all:
        return {
            "summary": summary,
            "filtered_total": len(filtered),
            "page": 1,
            "page_size": len(filtered),
            "items": filtered[:5000],
        }

    page = max(1, body.page)
    page_size = min(100, max(10, body.page_size))
    start = (page - 1) * page_size
    end = start + page_size

    return {
        "summary": summary,
        "filtered_total": len(filtered),
        "page": page,
        "page_size": page_size,
        "items": filtered[start:end],
    }
