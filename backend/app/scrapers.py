"""官网公告低频巡检抓取引擎：覆盖国考 + 8 省市（含海南南海先锋网/海南省考试局双源）。"""
import re
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.database import db_session

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# 9 个目标地区（含海南双源）的官方公告源配置
SCRAPE_SOURCES: List[Dict[str, str]] = [
    {
        "region_code": "hainan",
        "region_name": "海南省",
        "source_name": "南海先锋网（省委组织部）",
        "url": "https://www.nanhaixf.gov.cn/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "hainan",
        "region_name": "海南省",
        "source_name": "海南省考试局公务员专栏",
        "url": "https://ea.hainan.gov.cn/ywdt/gwyks/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "zhejiang",
        "region_name": "浙江省",
        "source_name": "浙江人事考试网",
        "url": "http://zjks.rlsbt.zj.gov.cn/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "guangdong",
        "region_name": "广东省",
        "source_name": "广东组织工作网",
        "url": "https://www.gdzz.gov.cn/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "jiangsu",
        "region_name": "江苏省",
        "source_name": "江苏省人事考试网",
        "url": "https://jshrss.jiangsu.gov.cn/col/col57253/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "shanghai",
        "region_name": "上海市",
        "source_name": "上海市人社局",
        "url": "https://rsj.sh.gov.cn/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "henan",
        "region_name": "河南省",
        "source_name": "河南省人事考试中心",
        "url": "http://www.hnrsks.com/",
        "exam_type": "省考",
        "mode": "html",
    },
    {
        "region_code": "guokao",
        "region_name": "国家公务员",
        "source_name": "国家公务员局专题",
        "url": "http://bm.scs.gov.cn/",
        "exam_type": "国考",
        "mode": "manual_hint",
    },
    {
        "region_code": "shandong",
        "region_name": "山东省",
        "source_name": "灯塔-党建在线（SPA）",
        "url": "https://www.dtdjzx.gov.cn/",
        "exam_type": "省考",
        "mode": "manual_hint",
    },
    {
        "region_code": "sichuan",
        "region_name": "四川省",
        "source_name": "四川省人社厅人事考试专栏",
        "url": "https://www.scpta.com.cn/",
        "exam_type": "省考",
        "mode": "manual_hint",
    },
]

# 考公招考公告精准过滤规则：
# 必须同时命中“对象词”和“公告词”，且不能命中周边考务/流程杂项词
SUBJECT_KEYWORDS = ("公务员", "选调生", "选调", "遴选", "参公")
NOTICE_KEYWORDS = ("公告", "简章")
EXCLUDE_KEYWORDS = (
    "隐私", "网站地图", "联系我们", "无障碍", "更多", "首页", "登录", "注册", "意见反馈",
    "温馨提醒", "温馨提示", "注意事项", "办理须知", "须知", "免缴", "减免", "违规违纪",
    "准考证", "成绩", "分数线", "体能", "体检", "考察", "拟录用", "公示", "递补", "调剂",
    "报名系统", "报名入口", "确认", "缴费", "考点", "考场", "违纪", "大纲", "问答", "电话",
    "面试", "资格复审", "资格审查", "延期", "疫情防控", "加分", "考前公告",
)


def _extract_year(text: str) -> int:
    m = re.search(r"(202[4-9])", text)
    return int(m.group(1)) if m else datetime.now().year


def _extract_date(text: str) -> str:
    m = re.search(r"(202[4-9])[-/.年](\d{1,2})[-/.月](\d{1,2})", text)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return datetime.now().strftime("%Y-%m-%d")


def _parse_announcements_from_html(html: str, base_url: str) -> List[Dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    seen_titles = set()
    items: List[Dict[str, str]] = []

    for a in soup.find_all("a", href=True):
        raw_title = (a.get("title") or a.get_text(" ", strip=True) or "").strip()
        title = re.sub(r"\s+", " ", raw_title)
        if len(title) < 10 or len(title) > 120:
            continue
        if any(ex in title for ex in EXCLUDE_KEYWORDS):
            continue
        if not any(kw in title for kw in SUBJECT_KEYWORDS):
            continue
        if not any(kw in title for kw in NOTICE_KEYWORDS):
            continue

        href = a["href"].strip()
        if not href or href.startswith(("javascript:", "#", "mailto:")):
            continue
        full_url = urljoin(base_url, href)

        if title in seen_titles:
            continue
        seen_titles.add(title)

        # 尝试从父元素文本里找发布日期
        parent_text = a.parent.get_text(" ", strip=True) if a.parent else ""
        pub_date = _extract_date(f"{title} {parent_text}")
        items.append({
            "title": title,
            "source_url": full_url,
            "exam_year": _extract_year(title),
            "published_at": pub_date,
        })
        if len(items) >= 12:
            break

    return items


async def scrape_single_source(source: Dict[str, str]) -> Dict[str, object]:
    region_code = source["region_code"]
    region_name = source["region_name"]
    source_name = source["source_name"]
    url = source["url"]

    if source.get("mode") == "manual_hint":
        msg = "该官网采用动态 SPA/专题跳转，建议点击官网入口人工核对"
        _save_log(region_code, region_name, source_name, url, "manual", 0, 0, msg)
        return {
            "region_code": region_code,
            "region_name": region_name,
            "source_name": source_name,
            "source_url": url,
            "status": "manual",
            "found_count": 0,
            "inserted_count": 0,
            "message": msg,
        }

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=12.0, follow_redirects=True, verify=False) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            # 自动处理中文老站可能的编码
            if resp.encoding is None or resp.encoding.lower() == "iso-8859-1":
                resp.encoding = resp.apparent_encoding or "utf-8"
            html = resp.text

        parsed = _parse_announcements_from_html(html, str(resp.url))
        inserted = 0
        with db_session() as conn:
            for item in parsed:
                exists = conn.execute(
                    "SELECT 1 FROM announcements WHERE region_code = ? AND title = ?",
                    (region_code, item["title"]),
                ).fetchone()
                if exists:
                    continue
                conn.execute(
                    """
                    INSERT INTO announcements
                    (region_code, region_name, exam_year, exam_type, title, source_url,
                     apply_start, apply_end, exam_date, total_recruit, status, published_at)
                    VALUES (?, ?, ?, ?, ?, ?, '', '', '', 0, '官网同步', ?)
                    """,
                    (
                        region_code,
                        region_name,
                        item["exam_year"],
                        source.get("exam_type", "省考"),
                        item["title"],
                        item["source_url"],
                        item["published_at"],
                    ),
                )
                inserted += 1

        msg = f"抓取成功：发现 {len(parsed)} 条考公相关公告，新增入库 {inserted} 条"
        _save_log(region_code, region_name, source_name, url, "ok", len(parsed), inserted, msg)
        return {
            "region_code": region_code,
            "region_name": region_name,
            "source_name": source_name,
            "source_url": url,
            "status": "ok",
            "found_count": len(parsed),
            "inserted_count": inserted,
            "message": msg,
        }
    except Exception as exc:
        msg = f"抓取异常：{type(exc).__name__}: {str(exc)[:100]}"
        _save_log(region_code, region_name, source_name, url, "error", 0, 0, msg)
        return {
            "region_code": region_code,
            "region_name": region_name,
            "source_name": source_name,
            "source_url": url,
            "status": "error",
            "found_count": 0,
            "inserted_count": 0,
            "message": msg,
        }


def _save_log(
    region_code: str,
    region_name: str,
    source_name: str,
    source_url: str,
    status: str,
    found_count: int,
    inserted_count: int,
    message: str,
):
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO scrape_logs
            (region_code, region_name, source_name, source_url, status, found_count, inserted_count, message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (region_code, region_name, source_name, source_url, status, found_count, inserted_count, message),
        )


async def run_scrape(region_code: Optional[str] = None) -> List[Dict[str, object]]:
    targets = [s for s in SCRAPE_SOURCES if not region_code or s["region_code"] == region_code]
    results = []
    for src in targets:
        results.append(await scrape_single_source(src))
    return results


def get_scraper_overview() -> List[Dict[str, object]]:
    """返回所有监控源及各自最新一次巡检状态。"""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT sl.*
            FROM scrape_logs sl
            INNER JOIN (
                SELECT source_url, MAX(id) AS max_id
                FROM scrape_logs
                GROUP BY source_url
            ) latest ON sl.id = latest.max_id
            """
        ).fetchall()
    latest_map = {r["source_url"]: dict(r) for r in rows}

    overview = []
    for src in SCRAPE_SOURCES:
        log = latest_map.get(src["url"])
        overview.append({
            "region_code": src["region_code"],
            "region_name": src["region_name"],
            "source_name": src["source_name"],
            "source_url": src["url"],
            "mode": src["mode"],
            "last_status": log["status"] if log else ("manual" if src["mode"] == "manual_hint" else "never"),
            "last_found": log["found_count"] if log else 0,
            "last_inserted": log["inserted_count"] if log else 0,
            "last_message": log["message"] if log else "尚未巡检",
            "last_run_at": log["created_at"] if log else "",
        })
    return overview
