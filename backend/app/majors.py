"""教育部高频考公专业大类映射与匹配工具。"""
from typing import List, Tuple

# 专业大类 -> 下属常见细分专业（覆盖考公 90%+ 高频专业）
MAJOR_TAXONOMY = {
    "计算机类": {
        "discipline": "工学",
        "majors": [
            "计算机科学与技术", "软件工程", "网络工程", "信息安全", "物联网工程",
            "数字媒体技术", "智能科学与技术", "数据科学与大数据技术", "人工智能",
            "网络空间安全", "区块链工程", "电子与计算机工程", "计算机应用技术",
        ],
    },
    "电子信息类": {
        "discipline": "工学",
        "majors": [
            "电子信息工程", "电子科学与技术", "通信工程", "微电子科学与工程",
            "光电信息科学与工程", "信息工程", "人工智能", "集成电路设计与集成系统",
        ],
    },
    "法学类": {
        "discipline": "法学",
        "majors": [
            "法学", "知识产权", "监狱学", "信用风险管理与法律防控", "国际经贸规则",
            "司法警察学", "社区矫正", "法律硕士", "民商法学", "刑法学", "宪法学与行政法学",
        ],
    },
    "公安学类": {
        "discipline": "法学",
        "majors": ["治安学", "侦查学", "边防管理", "禁毒学", "警犬技术", "经济犯罪侦查", "公安管理学"],
    },
    "经济学类": {
        "discipline": "经济学",
        "majors": [
            "经济学", "经济统计学", "国民经济管理", "资源与环境经济学", "商务经济学",
            "能源经济", "数字经济", "数量经济学", "西方经济学", "应用经济学",
        ],
    },
    "财政学类": {
        "discipline": "经济学",
        "majors": ["财政学", "税收学", "国际税收"],
    },
    "金融学类": {
        "discipline": "经济学",
        "majors": [
            "金融学", "金融工程", "保险学", "投资学", "金融数学", "信用管理",
            "经济与金融", "互联网金融", "金融科技",
        ],
    },
    "经济与贸易类": {
        "discipline": "经济学",
        "majors": ["国际经济与贸易", "贸易经济"],
    },
    "工商管理类": {
        "discipline": "管理学",
        "majors": [
            "工商管理", "市场营销", "会计学", "财务管理", "国际商务", "人力资源管理",
            "审计学", "资产评估", "物业管理", "文化产业管理", "劳动关系", "财务会计教育",
        ],
    },
    "财会审计类": {
        "discipline": "管理学",
        "majors": ["会计学", "财务管理", "审计学", "资产评估", "税收学", "财政学"],
    },
    "公共管理类": {
        "discipline": "管理学",
        "majors": [
            "公共事业管理", "行政管理", "劳动与社会保障", "土地资源管理",
            "城市管理", "海关管理", "交通管理", "海事管理", "公共关系学",
        ],
    },
    "管理科学与工程类": {
        "discipline": "管理学",
        "majors": ["管理科学", "信息管理与信息系统", "工程管理", "房地产开发与管理", "工程造价", "大数据管理与应用"],
    },
    "中国语言文学类": {
        "discipline": "文学",
        "majors": [
            "汉语言文学", "汉语言", "汉语国际教育", "中国少数民族语言文学",
            "古典文献学", "应用语言学", "秘书学",
        ],
    },
    "新闻传播学类": {
        "discipline": "文学",
        "majors": [
            "新闻学", "广播电视学", "广告学", "传播学", "编辑出版学",
            "网络与新媒体", "数字出版", "时尚传播", "国际新闻与传播",
        ],
    },
    "外国语言文学类": {
        "discipline": "文学",
        "majors": ["英语", "俄语", "德语", "法语", "西班牙语", "日语", "翻译", "商务英语"],
    },
    "数学类": {
        "discipline": "理学",
        "majors": ["数学与应用数学", "信息与计算科学", "数理基础科学", "数据计算及应用"],
    },
    "统计学类": {
        "discipline": "理学",
        "majors": ["统计学", "应用统计学", "经济统计学"],
    },
    "土木类": {
        "discipline": "工学",
        "majors": ["土木工程", "建筑环境与能源应用工程", "给排水科学与工程", "建筑电气与智能化", "城市地下空间工程", "道路桥梁与渡河工程"],
    },
    "机械类": {
        "discipline": "工学",
        "majors": ["机械工程", "机械设计制造及其自动化", "材料成型及控制工程", "机械电子工程", "工业设计", "过程装备与控制工程", "车辆工程"],
    },
    "临床医学类": {
        "discipline": "医学",
        "majors": ["临床医学", "麻醉学", "医学影像学", "眼视光医学", "精神医学", "放射医学"],
    },
    "公共卫生与预防医学类": {
        "discipline": "医学",
        "majors": ["预防医学", "食品卫生与营养学", "妇幼保健医学", "卫生监督"],
    },
    "教育学类": {
        "discipline": "教育学",
        "majors": ["教育学", "科学教育", "人文教育", "教育技术学", "学前教育", "小学教育", "特殊教育"],
    },
    "政治学类": {
        "discipline": "法学",
        "majors": ["政治学与行政学", "国际政治", "外交学", "国际事务与国际关系", "政治学、经济学与哲学"],
    },
    "马克思主义理论类": {
        "discipline": "法学",
        "majors": ["科学社会主义", "中国共产党历史", "思想政治教育", "马克思主义理论"],
    },
}

import re
from typing import Dict, List, Tuple

UNLIMITED_TOKENS = ("不限", "专业不限", "不限专业", "无限制", "不作要求", "无专业限制")
TIER_PREFIX_RE = re.compile(r"(研究生|硕士研究生|硕士|博士|本科|大专|专科)[^：:；;\n]{0,4}[：:]")


def parse_major_tiers(major_raw: str) -> Dict[str, str]:
    """解析分学历专业要求（如「研究生：不限；本科：经济学类」），未分段时返回空字典。"""
    raw = (major_raw or "").strip()
    if not raw:
        return {}
    matches = list(TIER_PREFIX_RE.finditer(raw))
    if not matches:
        return {}
    tiers: Dict[str, str] = {}
    for i, m in enumerate(matches):
        label = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        content = raw[start:end].strip().strip("；;、,， ")
        if label in ("研究生", "硕士研究生", "硕士", "博士"):
            key = "研究生"
        elif label == "本科":
            key = "本科"
        else:
            key = "大专"
        tiers[key] = f"{tiers[key]}；{content}" if (key in tiers and content) else content
    return tiers


def _tier_is_unlimited(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return True
    return any(tok in t for tok in UNLIMITED_TOKENS)


def extract_major_for_education(position_major_raw: str, user_education: str = "") -> Tuple[str, bool]:
    """根据考生学历提取对应的专业要求文本，并返回该学历下是否不限专业。"""
    raw = (position_major_raw or "").strip()
    if not raw:
        return "", True
    tiers = parse_major_tiers(raw)
    if not tiers:
        return raw, _tier_is_unlimited(raw)

    edu = (user_education or "").strip()
    if edu in ("硕士", "博士", "研究生"):
        target = tiers.get("研究生")
        if target is None:
            target = tiers.get("本科", raw)
        return target, _tier_is_unlimited(target)
    if edu == "本科":
        if "本科" in tiers:
            return tiers["本科"], _tier_is_unlimited(tiers["本科"])
        return raw, False
    if edu in ("大专", "专科"):
        if "大专" in tiers:
            return tiers["大专"], _tier_is_unlimited(tiers["大专"])
        return raw, False

    all_unlimited = all(_tier_is_unlimited(v) for v in tiers.values())
    return raw, all_unlimited


def is_unlimited_major_for_education(position_major_raw: str, user_education: str = "") -> bool:
    """判断在指定学历下，该岗位是否真正不限专业。"""
    _, is_unlim = extract_major_for_education(position_major_raw, user_education)
    return is_unlim


def expand_user_major(user_major: str) -> List[str]:
    """将用户的具体专业展开为：[原专业, 所属专业大类..., 所属学科门类...]"""
    m = (user_major or "").strip()
    if not m:
        return []
    terms = [m]
    for category, info in MAJOR_TAXONOMY.items():
        if m == category or m in info["majors"] or any(m in sub or sub in m for sub in info["majors"] if len(m) >= 2):
            if category not in terms:
                terms.append(category)
            # 去掉“类”字也作为兼容匹配（如“计算机”“法学”）
            short_cat = category[:-1] if category.endswith("类") else category
            if short_cat not in terms:
                terms.append(short_cat)
            if info["discipline"] not in terms:
                terms.append(info["discipline"])
    return terms


def match_major(user_major: str, position_major_raw: str, user_education: str = "") -> Tuple[str, str]:
    """
    判断用户专业是否满足岗位专业要求（支持按考生学历精准提取对应分段要求）。
    返回: (status, reason)
      status: 'matched' | 'review' | 'unmatched'
    """
    req, is_unlimited = extract_major_for_education(position_major_raw, user_education)
    if is_unlimited:
        return "matched", "不限专业"

    u = (user_major or "").strip()
    if not u:
        return "review", "未填写个人专业，填完后自动判别对口情况"

    expanded = expand_user_major(u)

    # 1. 精确命中用户原专业
    if u in req:
        return "matched", f"专业精确命中「{u}」"

    # 2. 命中专业大类（如 计算机类、工商管理类）
    for term in expanded[1:]:
        if term in req:
            # 如果只命中了超大门类（如“工学”“管理学”），且岗位写的是具体细分要求，做一下区分
            if term in ("工学", "理学", "文学", "法学", "经济学", "管理学", "医学", "教育学"):
                # 只要明确写了该门类（比如“经济学类”“法学类”“工学门类”），就算命中
                if f"{term}类" in req or f"{term}门类" in req or req == term or f"、{term}" in req or f"{term}、" in req:
                    return "matched", f"命中大类「{term}」"
            else:
                return "matched", f"命中专业大类「{term}」"

    # 3. 模糊表述（如“相关专业”“相近专业”）
    if "相关专业" in req or "相近专业" in req:
        # 如果大类关键词有重叠，标为存疑待核对
        for term in expanded:
            if len(term) >= 2 and term[:2] in req:
                return "review", "岗位含“相关/相近专业”模糊要求，建议电话确认"

    return "unmatched", "专业未命中（请核对专业要求）"
