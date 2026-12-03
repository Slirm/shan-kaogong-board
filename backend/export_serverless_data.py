r"""
本地数据加工厂：把 SQLite 中的公告与各省岗位清洗导出为 Serverless 静态分片 JSON 包。
用法：
  cd backend
  .\.venv\Scripts\python.exe export_serverless_data.py
导出目录默认：../cloudflare/data/
  - manifest.json         (地区列表、统计、更新时间、专业建议词典)
  - announcements.json    (已去重的纯净招考公告列表)
  - regions/<code >.json   (按省分片的精简岗位 JSON，按需懒加载)
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from app.config import TARGET_REGIONS
from app.database import db_session, init_db
from app.majors import MAJOR_TAXONOMY
from app.seed_data import seed_if_empty

DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent / "cloudflare" / "data"


def export_serverless_bundle(out_dir: Path = DEFAULT_OUT_DIR) -> Dict[str, object]:
    init_db()
    seed_if_empty()

    regions_dir = out_dir / "regions"
    regions_dir.mkdir(parents=True, exist_ok=True)

    with db_session() as conn:
        ann_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, region_code, region_name, exam_year, exam_type, title, source_url, "
                "apply_start, apply_end, exam_date, total_recruit, status, published_at "
                "FROM announcements ORDER BY published_at DESC, id DESC"
            ).fetchall()
        ]
        pos_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, region_code, region_name, city, exam_year, exam_type, "
                "department, position_name, position_code, area_code, unit_code, exam_category, "
                "recruit_count, education, degree, major_raw, political_status, "
                "fresh_grad_req, work_exp_req, hukou_req, gender_req, remark, extracted_flags "
                "FROM positions ORDER BY id ASC"
            ).fetchall()
        ]

    # 按地区分片整理岗位
    grouped: Dict[str, List[dict]] = {r["code"]: [] for r in TARGET_REGIONS}
    all_years = set()
    for row in pos_rows:
        flags = row.get("extracted_flags")
        if isinstance(flags, str):
            try:
                flags = json.loads(flags)
            except Exception:
                flags = []
        row["extracted_flags"] = flags if isinstance(flags, list) else []
        if row.get("exam_year") is not None:
            all_years.add(int(row["exam_year"]))
        grouped.setdefault(row["region_code"], []).append(row)

    available_years = sorted(all_years, reverse=True)
    default_year = available_years[0] if available_years else 2027

    def infer_scope_note(region_code: str, position_count: int) -> str:
        if region_code == "shandong" and position_count < 1000:
            return "省级机关"
        if region_code == "shanghai":
            return "全市"
        if region_code == "guokao":
            return "全国"
        return "全省"

    region_meta = []
    exported_files = []
    for reg in TARGET_REGIONS:
        code = reg["code"]
        items = grouped.get(code, [])
        file_path = regions_dir / f"{code}.json"
        file_path.write_text(
            json.dumps({"region_code": code, "items": items}, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        exported_files.append(str(file_path))

        city_counts: Dict[str, int] = {}
        cat_counts: Dict[str, int] = {}
        by_year: Dict[str, List[dict]] = {}
        for x in items:
            cname = (x.get("city") or "").strip() or "省直/未注明"
            city_counts[cname] = city_counts.get(cname, 0) + 1
            cat = (x.get("exam_category") or "").strip()
            if cat:
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
            yk = str(x.get("exam_year") or default_year)
            by_year.setdefault(yk, []).append(x)

        years_meta = {}
        for yk, y_items in by_year.items():
            yc: Dict[str, int] = {}
            ycat: Dict[str, int] = {}
            for x in y_items:
                cname = (x.get("city") or "").strip() or "省直/未注明"
                yc[cname] = yc.get(cname, 0) + 1
                cat = (x.get("exam_category") or "").strip()
                if cat:
                    ycat[cat] = ycat.get(cat, 0) + 1
            y_cities = [
                {"name": k, "position_count": v}
                for k, v in sorted(yc.items(), key=lambda kv: (-kv[1], kv[0]))
            ]
            y_cats = [
                {"name": k, "position_count": v}
                for k, v in sorted(ycat.items(), key=lambda kv: (-kv[1], kv[0]))
            ]
            years_meta[yk] = {
                "position_count": len(y_items),
                "recruit_total": sum(int(x.get("recruit_count") or 0) for x in y_items),
                "cities": y_cities,
                "exam_categories": y_cats,
                "scope_note": infer_scope_note(code, len(y_items)),
            }

        cities = [
            {"name": k, "position_count": v}
            for k, v in sorted(city_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        ]
        exam_categories = [
            {"name": k, "position_count": v}
            for k, v in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        ]
        region_meta.append({
            **reg,
            "position_count": len(items),
            "recruit_total": sum(int(x.get("recruit_count") or 0) for x in items),
            "cities": cities,
            "exam_categories": exam_categories,
            "years_meta": years_meta,
        })

    # 专业自动补全列表
    majors = set()
    for cat, info in MAJOR_TAXONOMY.items():
        majors.add(cat)
        for m in info["majors"]:
            majors.add(m)

    manifest = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "available_years": available_years,
        "default_year": default_year,
        "regions": region_meta,
        "majors": sorted(majors),
        "total_positions": len(pos_rows),
        "total_announcements": len(ann_rows),
    }

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    ann_path = out_dir / "announcements.json"
    ann_path.write_text(
        json.dumps({"items": ann_rows}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    return {
        "out_dir": str(out_dir),
        "generated_at": manifest["generated_at"],
        "total_positions": len(pos_rows),
        "total_announcements": len(ann_rows),
        "region_files": len(exported_files),
    }


if __name__ == "__main__":
    summary = export_serverless_bundle()
    print("Serverless 数据包导出完成：", json.dumps(summary, ensure_ascii=False, indent=2))
