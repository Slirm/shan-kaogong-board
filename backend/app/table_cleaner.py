"""
通用「公务员考试职位表」批量解压、跨省表头归一、清洗校验与直灌看板引擎。
已实测适配：浙江 2027 (.xlsx)、广东 2027 (.zip 6-sheet)、海南 2026 (.xls)、江苏 2027 (15-table .zip/.xls) 等。
特性：
1. 表头探测先走别名字典再判定，彻底适配「招录机关名称 / 招考单位 / 部门名称 / 单位名称 / 用人司局」；
2. 保留代码前导零（仅去浮点 .0 尾缀）；
3. 支持多专业列自动合并（如广东/海南拆分的研究生/本科/专科专业列）；
4. 规范化「是/否」布尔列（是否限应届、是否要求2年以上基层工作经历）及「全国 -> 不限」；
5. 自动从浙江机关名推断地市、从江苏职位代码段（60-69/90-96）识别应届/基层要求；
6. 自动兼容 .xls / .xlsx / .zip（含 UTF-8 与 GBK 裸字节双解码），自动跳过非职位表附件（如专业目录、咨询电话）。
"""
import json
import os
import re
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.config import TARGET_REGIONS
from app.database import db_session, init_db
from app.excel_parser import extract_remark_flags

CANON: Dict[str, List[str]] = {
    "department": [
        "招录机关名称", "单位名称", "招录机关", "招录单位", "招考单位",
        "用人单位", "用人司局", "部门名称", "招考机关", "机关名称", "单位",
    ],
    "position_name": ["职位名称", "招考职位", "岗位名称", "职位", "岗位"],
    "position_code": ["职位代码", "岗位代码", "职位编码", "岗位编码", "职位编号"],
    "recruit_count": [
        "考录人数", "招考名额", "招录名额", "招录计划", "招考人数", "招录人数", "招聘人数",
        "录用人数", "拟招录人数", "计划招录人数", "计划数", "人数",
    ],
    "education": ["学历要求", "学历", "最低学历", "文化程度"],
    "degree": ["学位要求", "学位"],
    "major_raw": [
        "大学本科专业要求", "大学专科专业要求", "本科专业要求", "研究生专业要求",
        "研究生专业名称及代码", "本科专业名称及代码", "大专专业名称及代码", "专科专业名称及代码",
        "专业要求", "专业", "所学专业", "专业名称", "学科专业",
        "研究生专业", "本科专业", "大专专业", "专科专业", "专业名称及代码",
    ],
    "political_status": ["政治面貌要求", "政治面貌"],
    "fresh_grad_req": [
        "是否限应届毕业生报考", "是否限应届", "应届要求", "招考对象",
        "招录对象", "考录对象", "毕业生要求", "对象",
    ],
    "work_exp_req": [
        "是否要求2年以上基层工作经历", "基层工作最低年限", "基层工作经历",
        "现有身份要求", "工作经历", "基层工作年限", "服务基层项目工作经历",
    ],
    "hukou_req": ["户籍要求", "生源地", "户籍", "户籍或生源地", "考录范围", "籍贯"],
    "gender_req": ["性别要求", "性别"],
    "remark": ["其它", "其他", "其它条件", "其他条件", "备注", "资格条件", "其他要求", "附加条件"],
    "position_desc": ["职位简介", "职位描述", "岗位简介", "工作内容"],
    "exam_category": ["公共科目笔试类别", "考试类别", "科目类别", "职位类别", "职位属性", "职位类型", "专业类别", "试卷类别", "类别"],
    "city": ["考区", "地区、部门", "地区名称", "所属地区", "地区", "地市", "区域", "工作地点", "所在市", "市州", "行政区划"],
    "area_code": ["地区代码", "考区代码", "区域代码"],
    "unit_code": ["单位代码", "单位编码", "部门代码"],
}

# 按长度降序匹配，避免短词抢占长词
ALIAS_EXACT: Dict[str, str] = {alias: key for key, aliases in CANON.items() for alias in aliases}
ALIAS_FUZZY: List[Tuple[str, str]] = sorted(
    [(alias, key) for key, aliases in CANON.items() for alias in aliases if len(alias) >= 2],
    key=lambda x: -len(x[0]),
)

ZJ_CITIES = ("杭州", "宁波", "温州", "嘉兴", "湖州", "绍兴", "金华", "衢州", "舟山", "台州", "丽水")

ZJ_AREA_MAP = {
    "3301": "杭州市", "3302": "宁波市", "3303": "温州市", "3304": "嘉兴市",
    "3305": "湖州市", "3306": "绍兴市", "3307": "金华市", "3308": "衢州市",
    "3309": "舟山市", "3310": "台州市", "3311": "丽水市",
}

JS_AREA_MAP = {
    "00": "省级机关", "01": "南京市", "02": "无锡市", "03": "徐州市",
    "04": "常州市", "05": "苏州市", "06": "南通市", "07": "连云港市",
    "08": "淮安市", "09": "盐城市", "10": "扬州市", "11": "镇江市",
    "12": "泰州市", "13": "宿迁市", "99": "垂管系统",
}

SH_DISTRICTS = (
    "浦东新区", "黄浦区", "徐汇区", "长宁区", "静安区", "普陀区", "虹口区", "杨浦区",
    "闵行区", "宝山区", "嘉定区", "金山区", "松江区", "青浦区", "奉贤区", "崇明区",
)


def norm_head(v: Any) -> str:
    return re.sub(r"\s+", "", str(v or "")).replace("\u3000", "").replace("\xa0", "")


def norm_text(v: Any) -> str:
    if v is None:
        return ""
    s = str(v).replace("\u3000", " ").replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s.replace("\r", "\n"))
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def to_int(v: Any, default: int = 1) -> int:
    if isinstance(v, (int, float)):
        return max(1, int(v)) if v > 0 else default
    s = str(v or "").strip()
    if re.fullmatch(r"\d+(\.0+)?", s):
        return max(1, int(float(s)))
    m = re.search(r"\d+", s)
    return max(1, int(m.group())) if m else default


def keep_code(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    if not s:
        return ""
    if re.fullmatch(r"\d+\.0+", s):
        return s.split(".", 1)[0]
    return s


def zip_real_name(info: zipfile.ZipInfo) -> str:
    raw = info.filename
    if info.flag_bits & 0x800:
        return raw
    if any("\u4e00" <= ch <= "\u9fff" for ch in raw):
        return raw
    for enc in ("cp437", "utf-8"):
        try:
            decoded = raw.encode(enc).decode("gbk")
            if any("\u4e00" <= ch <= "\u9fff" for ch in decoded):
                return decoded
        except Exception:
            continue
    return raw


def extract_zip_tables(zip_path: str) -> str:
    tmp = tempfile.mkdtemp(prefix="gwy_zip_")
    with zipfile.ZipFile(zip_path) as zf:
        for idx, info in enumerate(zf.infolist()):
            if info.is_dir():
                continue
            real = zip_real_name(info)
            base = os.path.basename(real)
            if not base.lower().endswith((".xls", ".xlsx")) or base.startswith("~$"):
                continue
            # 自动跳过附件包里的非职位表（专业目录、咨询电话等）
            if any(skip in base for skip in ("专业参考目录", "专业目录", "咨询电话", "联系方式")):
                continue
            dst = os.path.join(tmp, base)
            if os.path.exists(dst):
                stem, ext = os.path.splitext(base)
                dst = os.path.join(tmp, f"{stem}_{idx}{ext}")
            with open(dst, "wb") as f:
                f.write(zf.read(info))
    return tmp


def read_excel_grids(path: str) -> List[Tuple[str, List[List[Any]]]]:
    lower = path.lower()
    if lower.endswith(".xls"):
        import xlrd
        wb = xlrd.open_workbook(path)
        return [
            (sh.name, [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)])
            for sh in wb.sheets()
        ]
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    res = [(sh.title, [list(row) for row in sh.iter_rows(values_only=True)]) for sh in wb.worksheets]
    wb.close()
    return res


def _match_header_key(head: str) -> str:
    if not head:
        return ""
    if head in ALIAS_EXACT:
        return ALIAS_EXACT[head]
    # 排除干扰列，但保留职位属性/职位类型作为考试类别
    if any(bad in head for bad in ("加试", "咨询电话", "上报单位", "体能", "心理", "职位大类", "职位小类", "开考比例")):
        return ""
    for alias, key in ALIAS_FUZZY:
        if alias in head:
            return key
    return ""


def _infer_city(d: Dict[str, Any], region_code: str, file_stem: str, sheet_name: str) -> str:
    raw_city = d.get("city", "").strip()
    pcode = d.get("position_code", "").strip()
    acode = d.get("area_code", "").strip()

    # 1. 浙江：按官方职位代码第 2~5 位（3301~3311）精准映射 11 地市 + 省直，并补齐地区代码
    if region_code == "zhejiang":
        if len(pcode) >= 5 and pcode[1:3] == "33":
            pref4 = pcode[1:5]
            if not acode:
                d["area_code"] = pref4
            if pref4 in ZJ_AREA_MAP:
                return ZJ_AREA_MAP[pref4]
            return "省直"
        if raw_city:
            return raw_city
        dept = d.get("department", "")
        for c in ZJ_CITIES:
            if c in dept:
                return f"{c}市"
        return "省直"

    # 2. 江苏：按地区代码前 2 位归并为干净的 13 地市 + 省级机关/垂管，原区县名若不同则保留在职位简介/单位上下文
    if region_code == "jiangsu":
        if len(acode) >= 2 and acode[:2] in JS_AREA_MAP:
            pref_city = JS_AREA_MAP[acode[:2]]
            if raw_city and raw_city != pref_city and raw_city not in d.get("department", ""):
                d["department"] = f"[{raw_city}] {d.get('department', '')}"
            return pref_city
        if "垂管" in f"{file_stem} {sheet_name}":
            return "垂管系统"
        if "省级" in f"{file_stem} {sheet_name}":
            return "省级机关"

    # 3. 上海：按招录机关识别 16 区 + 市级机关
    if region_code == "shanghai":
        dept = d.get("department", "")
        for dist in SH_DISTRICTS:
            if dist in dept or dist[:-1] in dept:
                return dist
        return "市级机关"

    # 4. 山东省级表：若无地市列，默认省直机关
    if region_code == "shandong" and not raw_city:
        return "省直机关"

    if raw_city:
        return raw_city
    m_city = re.search(r"([\u4e00-\u9fff]{2,5}(?:市|州|盟)|省级机关|省直|垂管)", f"{file_stem} {sheet_name}")
    return m_city.group(1) if m_city else ""


def _infer_structured_fields(d: Dict[str, Any], region_code: str) -> None:
    other = d.get("remark", "") or ""
    desc = d.get("position_desc", "") or ""
    combined = f"{other} {desc} {d.get('work_exp_req', '')} {d.get('fresh_grad_req', '')}"

    # 1. 规范化「是否限应届」「考录对象」「是否要求2年以上基层工作经历」
    fg = (d.get("fresh_grad_req") or "").strip()
    if fg == "是":
        d["fresh_grad_req"] = "仅限应届高校毕业生"
    elif fg in ("否", "无", "") or "社会在职" in fg or "社会人员" in fg:
        # 四川「应届高校毕业生和符合条件的社会在职、非在职人员」实际为不限应届
        d["fresh_grad_req"] = ""
    elif "基层工作经历" in fg:
        if not d.get("work_exp_req"):
            d["work_exp_req"] = fg
        d["fresh_grad_req"] = ""

    we = (d.get("work_exp_req") or "").strip()
    if we == "是":
        d["work_exp_req"] = "2年以上基层工作经历"
    elif we in ("否", "无", "无限制"):
        d["work_exp_req"] = "不限"
    elif "应届" in we and not d.get("fresh_grad_req"):
        # 浙江「现有身份要求」有时填“2027年普通高校应届毕业生”
        d["fresh_grad_req"] = we
        d["work_exp_req"] = "不限"

    # 2. 江苏代码段规则（60-69 面向应届生，90-96 服务基层项目）
    pcode = d.get("position_code", "")
    if region_code == "jiangsu" and re.fullmatch(r"\d{1,2}", pcode):
        pcode_2 = pcode.zfill(2)
        d["position_code"] = pcode_2
        num = int(pcode_2)
        if 60 <= num <= 69 and not d.get("fresh_grad_req"):
            d["fresh_grad_req"] = "仅限应届高校毕业生"
        elif 90 <= num <= 96 and (not d.get("work_exp_req") or d.get("work_exp_req") == "不限"):
            d["work_exp_req"] = "服务基层项目人员"

    # 3. 补全剩余字段
    if not d.get("fresh_grad_req"):
        if re.search(r"仅限.*?应届|限.*?应届|202[567]年(?:普通)?高校(?:应届)?毕业生|应届毕业生", other):
            d["fresh_grad_req"] = "仅限应届高校毕业生"
        else:
            d["fresh_grad_req"] = "不限"

    if not d.get("political_status"):
        d["political_status"] = "中共党员" if "中共党员" in other else "不限"

    if not d.get("work_exp_req"):
        m = re.search(r"([235二两三五]年(?:以上|及以上)?基层工作经历)", other)
        d["work_exp_req"] = m.group(1) if m else "不限"

    hk = (d.get("hukou_req") or "").strip()
    if hk in ("全国", "无", "无限制", ""):
        m = re.search(r"(限[^，。；;\s]{1,10}(?:户籍|生源|常住户口)|本(?:省|市|区|县)户籍)", other)
        d["hukou_req"] = m.group(1) if m else "不限"

    if not d.get("gender_req"):
        if re.search(r"限男性|仅限男|男性报考", other):
            d["gender_req"] = "限男性"
        elif re.search(r"限女性|仅限女|女性报考", other):
            d["gender_req"] = "限女性"
        else:
            d["gender_req"] = "不限"

    if not d.get("degree"):
        if "博士" in combined:
            d["degree"] = "博士及以上"
        elif "硕士" in d.get("education", ""):
            d["degree"] = "硕士及以上"
        elif "学士" in combined or "相应学位" in combined:
            d["degree"] = "学士及以上"
        else:
            d["degree"] = "不限"

    if desc and desc not in other:
        d["remark"] = f"{other}\n【职位简介】{desc}".strip() if other else f"【职位简介】{desc}"


def collect_and_clean(paths: List[str], region_code: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    excel_files: List[str] = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, fs in os.walk(p):
                for f in fs:
                    if f.startswith("~$"):
                        continue
                    fp = os.path.join(root, f)
                    if f.lower().endswith((".xls", ".xlsx")):
                        if not any(skip in f for skip in ("专业参考目录", "专业目录", "咨询电话", "联系方式")):
                            excel_files.append(fp)
                    elif f.lower().endswith(".zip"):
                        extracted = extract_zip_tables(fp)
                        excel_files.extend(
                            os.path.join(extracted, x) for x in sorted(os.listdir(extracted))
                        )
        elif p.lower().endswith(".zip"):
            extracted = extract_zip_tables(p)
            excel_files.extend(os.path.join(extracted, x) for x in sorted(os.listdir(extracted)))
        elif p.lower().endswith((".xls", ".xlsx")):
            excel_files.append(p)

    excel_files = sorted(set(excel_files))
    rows: List[Dict[str, Any]] = []
    skipped_files: List[str] = []

    for fp in excel_files:
        try:
            grids = read_excel_grids(fp)
        except Exception as exc:
            skipped_files.append(f"{os.path.basename(fp)}: {exc}")
            continue

        file_stem = Path(fp).stem
        for sheet_name, grid in grids:
            hdr_r = None
            col_keys: List[str] = []
            raw_heads: List[str] = []
            for r in range(min(15, len(grid))):
                heads = [norm_head(x) for x in grid[r]]
                mapped = [_match_header_key(h) for h in heads]
                matched_count = sum(1 for k in mapped if k)
                if "department" in mapped and "position_name" in mapped and matched_count >= 4:
                    hdr_r = r
                    col_keys = mapped
                    raw_heads = heads
                    break
            if hdr_r is None:
                continue

            for r in range(hdr_r + 1, len(grid)):
                vals = [norm_text(x) for x in grid[r]]
                if not any(vals):
                    continue
                d: Dict[str, Any] = {}
                major_parts: List[str] = []
                for idx, (k, h, v) in enumerate(zip(col_keys, raw_heads, vals)):
                    if not k or not v:
                        continue
                    if k in ("position_code", "area_code", "unit_code"):
                        v = keep_code(grid[r][idx])
                    if k == "major_raw":
                        # 合并多列专业要求（如研究生/本科/专科分列）
                        if "研究生" in h:
                            major_parts.append(f"研究生：{v}")
                        elif "本科" in h:
                            major_parts.append(f"本科：{v}")
                        elif "大专" in h or "专科" in h:
                            major_parts.append(f"专科：{v}")
                        else:
                            major_parts.append(v)
                    elif k == "department" and k in d:
                        if v != d[k] and v not in ("内设处室", "机关科室", "局机关") and v not in d[k]:
                            d[k] = f"{d[k]} · {v}"
                    elif k not in d:
                        d[k] = v
                    elif k == "remark":
                        d[k] = f"{d[k]}；{v}"

                if major_parts:
                    d["major_raw"] = "；".join(major_parts)

                dept = d.get("department", "")
                if not dept or dept in ("合计", "总计", "单位名称", "招录机关", "招录机关名称", "招考单位"):
                    continue

                d["recruit_count"] = to_int(d.get("recruit_count"), default=1)
                d["city"] = _infer_city(d, region_code, file_stem, sheet_name)
                # 统一规范考试类别（如江苏 A/B/C -> A类/B类/C类，上海合并 Sheet 名与专业类别）
                cat = (d.get("exam_category") or "").strip()
                if cat in ("A", "B", "C"):
                    cat = f"{cat}类"
                elif region_code == "shanghai" and sheet_name and sheet_name != cat:
                    cat = f"{sheet_name}·{cat}" if cat else sheet_name
                elif not cat and sheet_name and sheet_name not in ("职位表", "Sheet1", "全部职位"):
                    cat = sheet_name
                d["exam_category"] = cat
                if not d.get("position_name"):
                    d["position_name"] = "综合管理岗"
                if not d.get("education"):
                    d["education"] = "本科及以上"
                if not d.get("major_raw"):
                    d["major_raw"] = "不限"

                _infer_structured_fields(d, region_code)
                d["sheet_name"] = sheet_name
                d["source_file"] = os.path.basename(fp)
                rows.append(d)

    total_recruit = sum(int(r["recruit_count"]) for r in rows)
    keys = [
        (r.get("area_code", ""), r.get("unit_code", ""), r.get("position_code", ""), r.get("department", ""), r.get("position_name", ""))
        for r in rows
    ]
    dup_count = sum(v - 1 for v in Counter(keys).values() if v > 1)
    stats = {
        "files_scanned": len(excel_files),
        "skipped_files": skipped_files,
        "row_count": len(rows),
        "total_recruit": total_recruit,
        "duplicate_keys": dup_count,
    }
    return rows, stats


def import_cleaned_to_db(
    paths: List[str],
    region_code: str,
    exam_year: int = 2027,
    exam_type: str = "省考",
    replace_existing: bool = True,
) -> Dict[str, Any]:
    init_db()
    region_map = {r["code"]: r["name"] for r in TARGET_REGIONS}
    region_name = region_map.get(region_code, region_code)

    rows, stats = collect_and_clean(paths, region_code=region_code)
    if not rows:
        return {"ok": False, "region_name": region_name, **stats}

    batch_id = f"sop-{region_code}-{exam_year}"
    db_rows = []
    for d in rows:
        remark = d.get("remark", "")
        gender_req = d.get("gender_req", "不限")
        hukou_req = d.get("hukou_req", "不限")
        flags = json.dumps(extract_remark_flags(remark, gender_req, hukou_req), ensure_ascii=False)

        db_rows.append((
            region_code,
            region_name,
            d.get("city", ""),
            exam_year,
            exam_type,
            d.get("department", ""),
            d.get("position_name", ""),
            d.get("position_code", ""),
            d.get("area_code", ""),
            d.get("unit_code", ""),
            d.get("exam_category", ""),
            int(d.get("recruit_count") or 1),
            d.get("education", "本科及以上"),
            d.get("degree", "不限"),
            d.get("major_raw", "不限"),
            d.get("political_status", "不限"),
            d.get("fresh_grad_req", "不限"),
            d.get("work_exp_req", "不限"),
            hukou_req,
            gender_req,
            remark,
            flags,
            batch_id,
        ))

    with db_session() as conn:
        if replace_existing:
            conn.execute("DELETE FROM positions WHERE region_code = ?", (region_code,))
        conn.executemany(
            """
            INSERT INTO positions
            (region_code, region_name, city, exam_year, exam_type,
             department, position_name, position_code, area_code, unit_code, exam_category,
             recruit_count, education, degree, major_raw, political_status,
             fresh_grad_req, work_exp_req, hukou_req, gender_req, remark, extracted_flags, source_batch)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            db_rows,
        )

    return {"ok": True, "region_name": region_name, "imported": len(db_rows), **stats}
