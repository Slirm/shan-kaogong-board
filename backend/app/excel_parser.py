"""政府招考 Excel 职位表解析器：支持 .xlsx / .xls、自动探测表头、大模型/规则字段映射、备注隐性条件提取。"""
import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
import openpyxl
import xlrd

from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

# 标准字段定义
STANDARD_FIELDS = [
    ("department", "招录机关/单位"),
    ("position_name", "职位名称"),
    ("position_code", "职位代码"),
    ("city", "所在城市/地区"),
    ("recruit_count", "招考人数"),
    ("education", "学历要求"),
    ("degree", "学位要求"),
    ("major_raw", "专业要求"),
    ("political_status", "政治面貌"),
    ("fresh_grad_req", "应届/高校毕业生要求"),
    ("work_exp_req", "基层工作经历"),
    ("hukou_req", "户籍/生源地要求"),
    ("gender_req", "性别要求"),
    ("remark", "备注/其他条件"),
]

# 本地规则映射词典（无 LLM Key 时的默认兜底）
HEADER_RULES: Dict[str, List[str]] = {
    "department": ["招录机关", "招考单位", "用人司局", "部门名称", "单位名称", "招录单位", "机关名称", "招考机关"],
    "position_name": ["职位名称", "招考职位", "岗位名称", "职位", "岗位"],
    "position_code": ["职位代码", "岗位代码", "职位编号", "代码"],
    "city": ["地区", "地市", "考区", "工作地点", "所在市", "市州", "行政区划", "机构层级"],
    "recruit_count": ["招考人数", "招录人数", "计划数", "人数", "录用计划", "计划招录"],
    "education": ["学历", "学历要求", "最低学历", "文化程度"],
    "degree": ["学位", "学位要求"],
    "major_raw": ["专业", "专业要求", "专业名称", "学科专业", "本科专业", "研究生专业"],
    "political_status": ["政治面貌"],
    "fresh_grad_req": ["应届", "毕业生", "招考对象", "招录对象", "对象"],
    "work_exp_req": ["基层工作", "工作经历", "工作年限"],
    "hukou_req": ["户籍", "生源", "籍贯"],
    "gender_req": ["性别"],
    "remark": ["备注", "其他条件", "其他要求", "职位简介", "说明", "附加条件"],
}


def read_excel_sheets(file_bytes: bytes, filename: str) -> Dict[str, List[List[str]]]:
    """读取 .xlsx 或 .xls 的所有非空 Sheet，统一返回字符串二维数组。"""
    ext = (filename or "").lower().rsplit(".", 1)[-1]
    sheets: Dict[str, List[List[str]]] = {}

    if ext == "xls":
        book = xlrd.open_workbook(file_contents=file_bytes)
        for sheet in book.sheets():
            rows = []
            for r in range(sheet.nrows):
                row_vals = [str(sheet.cell_value(r, c)).strip() for c in range(sheet.ncols)]
                if any(row_vals):
                    rows.append(row_vals)
            if rows:
                sheets[sheet.name] = rows
    else:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
        for name in wb.sheetnames:
            ws = wb[name]
            rows = []
            for row in ws.iter_rows(values_only=True):
                row_vals = ["" if v is None else str(v).strip() for v in row]
                if any(row_vals):
                    rows.append(row_vals)
            if rows:
                sheets[name] = rows
        wb.close()

    return sheets


def detect_header_row(rows: List[List[str]]) -> int:
    """自动探测真正的表头行（跳过前几行合并大标题/填表说明）。"""
    keywords = ("招录", "招考", "职位", "岗位", "学历", "专业", "人数", "备注", "单位", "机关", "代码")
    best_idx = 0
    best_score = -1
    for idx, row in enumerate(rows[:15]):
        non_empty = [c for c in row if c]
        if len(non_empty) < 3:
            continue
        score = sum(1 for cell in non_empty if any(k in cell for k in keywords))
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def rule_based_mapping(headers: List[str]) -> Dict[str, str]:
    """根据规则将标准字段映射到原始表头列名。"""
    mapping: Dict[str, str] = {}
    used_headers = set()

    for field, patterns in HEADER_RULES.items():
        for pat in patterns:
            matched_col = None
            for h in headers:
                if not h or h in used_headers:
                    continue
                if pat in h:
                    matched_col = h
                    break
            if matched_col:
                mapping[field] = matched_col
                used_headers.add(matched_col)
                break
    return mapping


async def suggest_header_mapping(headers: List[str], sample_rows: List[List[str]]) -> Tuple[Dict[str, str], str]:
    """
    优先使用配置的 OpenAI 兼容大模型推断表头映射，未配置或调用失败时自动回退本地规则。
    返回: (mapping, method) 其中 method 为 'llm' 或 'rule'
    """
    fallback = rule_based_mapping(headers)
    if not LLM_API_KEY:
        return fallback, "rule"

    fields_desc = "\n".join([f"- {k}: {label}" for k, label in STANDARD_FIELDS])
    preview = [dict(zip(headers, r)) for r in sample_rows[:3]]
    prompt = (
        "你是一个中国公务员招考职位表数据清洗专家。请根据给定的原始 Excel 表头和前 3 行样例数据，"
        "将原始列名映射到以下标准字段中（仅返回 JSON 对象，key 为标准字段名，value 为原始列名；找不到的字段不要输出）：\n"
        f"{fields_desc}\n\n"
        f"原始表头：{json.dumps(headers, ensure_ascii=False)}\n"
        f"样例数据：{json.dumps(preview, ensure_ascii=False)}\n"
        "请只输出纯 JSON，不要带 markdown 代码块。"
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{LLM_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": LLM_MODEL,
                    "temperature": 0.1,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"].strip()
            # 去掉可能的 ```json 包裹
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
            parsed = json.loads(content)
            valid_keys = {k for k, _ in STANDARD_FIELDS}
            valid_headers = set(headers)
            cleaned = {
                k: v for k, v in parsed.items()
                if k in valid_keys and isinstance(v, str) and v in valid_headers
            }
            if cleaned:
                # 用本地规则补齐大模型遗漏的明显字段
                for k, v in fallback.items():
                    cleaned.setdefault(k, v)
                return cleaned, "llm"
    except Exception:
        pass

    return fallback, "rule"


def extract_remark_flags(remark: str, gender_req: str = "", hukou_req: str = "") -> List[str]:
    """从备注栏和隐性条件中提取高频风险标签，便于前端高亮和筛选。"""
    text = f"{remark or ''} {gender_req or ''} {hukou_req or ''}"
    flags: List[str] = []

    patterns = [
        ("限男性", r"限男性|男性报考|仅限男|适宜男性"),
        ("限女性", r"限女性|女性报考|仅限女|适宜女性"),
        ("需英语四级", r"四级|CET-?4|425"),
        ("需英语六级", r"六级|CET-?6"),
        ("需法考A证", r"法律职业资格|法考|司法考试"),
        ("需注册会计师", r"注册会计师|CPA"),
        ("有最低服务年限", r"服务年限|最低服务|满[3-5三四五]年"),
        ("需出差/值班", r"出差|夜班|值班|24小时|艰苦边远|山区|海岛"),
        ("限本省/市户籍", r"本省户籍|本市户籍|本地户籍|生源地|常住户口"),
        ("仅限应届生", r"仅限应届|限应届|高校应届毕业生"),
        ("限中共党员", r"中共党员|党员（含预备）"),
        ("需体能测评", r"体能测评|体能测试|人民警察"),
    ]
    for label, pat in patterns:
        if re.search(pat, text, flags=re.IGNORECASE):
            flags.append(label)
    return flags


def parse_recruit_count(val: Any) -> int:
    s = str(val or "").strip()
    m = re.search(r"\d+", s)
    return int(m.group()) if m else 1
