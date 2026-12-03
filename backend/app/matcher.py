"""个人条件档案三态匹配引擎：输出 matched（完全符合）/ review（存疑待核对）/ unmatched（不符合）。"""
import json
import re
from typing import Any, Dict, List

from app.majors import match_major

EDU_RANK = {
    "大专": 1,
    "本科": 2,
    "硕士": 3,
    "博士": 4,
}


def _check_education(user_edu: str, req: str) -> tuple[str, str]:
    if not user_edu or not req or "不限" in req:
        return "matched", ""
    u_rank = EDU_RANK.get(user_edu, 2)
    req_clean = req.strip()

    # 处理“仅限本科”“限本科”等精确限制
    if "仅限" in req_clean or ("限" in req_clean and "及以上" not in req_clean and "以上" not in req_clean):
        for k, r in EDU_RANK.items():
            if k in req_clean:
                if u_rank == r:
                    return "matched", ""
                return "unmatched", f"学历要求为「{req_clean}」"

    # 默认为最低门槛“及以上”
    min_rank = 1
    if "博士" in req_clean:
        min_rank = 4
    elif "硕士" in req_clean or "研究生" in req_clean:
        min_rank = 3
    elif "本科" in req_clean:
        min_rank = 2
    elif "大专" in req_clean or "专科" in req_clean:
        min_rank = 1

    if u_rank >= min_rank:
        return "matched", ""
    return "unmatched", f"学历不足（要求：{req_clean}）"


def _check_political(user_pol: str, req: str) -> tuple[str, str]:
    if not user_pol or not req or "不限" in req:
        return "matched", ""
    if "党员" in req:
        if "党员" in user_pol:
            return "matched", ""
        if "共青团员" in req and "团员" in user_pol:
            return "matched", ""
        return "unmatched", f"政治面貌不符（要求：{req}）"
    return "matched", ""


def _check_fresh_grad(is_fresh: str, req: str) -> tuple[str, str]:
    if not is_fresh or not req or "不限" in req:
        return "matched", ""
    if "仅限应届" in req or "应届" in req and "非应届" not in req:
        if is_fresh in ("应届生", "择业期应届"):
            return "matched", ""
        return "unmatched", f"仅限应届生（岗位要求：{req}）"
    return "matched", ""


def _check_work_exp(user_exp: str, req: str) -> tuple[str, str]:
    if not user_exp or not req or "不限" in req or "无限制" in req:
        return "matched", ""
    m = re.search(r"(\d+|二|两|三|五)年", req)
    if m:
        num_map = {"二": 2, "两": 2, "三": 3, "五": 5}
        raw_n = m.group(1)
        need_years = int(raw_n) if raw_n.isdigit() else num_map.get(raw_n, 2)
        user_years = 0
        if "2年以上" in user_exp or "2年" in user_exp:
            user_years = 2
        elif "3年以上" in user_exp:
            user_years = 3
        elif "5年以上" in user_exp:
            user_years = 5
        elif "1年" in user_exp:
            user_years = 1
        if user_years < need_years:
            return "unmatched", f"基层工作经历不足（要求：{req}）"
    return "matched", ""


def _check_gender(user_gender: str, gender_req: str, remark: str) -> tuple[str, str]:
    combined = f"{gender_req or ''} {remark or ''}"
    need_male = "限男性" in combined or "仅限男" in combined or "男性报考" in combined
    need_female = "限女性" in combined or "仅限女" in combined or "女性报考" in combined

    if not user_gender or user_gender == "不限":
        if need_male:
            return "review", "岗位限男性报考（你尚未填写性别，请核对）"
        if need_female:
            return "review", "岗位限女性报考（你尚未填写性别，请核对）"
        return "matched", ""

    if need_male and user_gender != "男":
        return "unmatched", "岗位限男性报考"
    if need_female and user_gender != "女":
        return "unmatched", "岗位限女性报考"
    if ("适宜男性" in combined and user_gender != "男") or ("适宜女性" in combined and user_gender != "女"):
        return "review", "备注提及性别倾向（适宜特定性别），建议确认"
    return "matched", ""


def _check_hukou(user_hukou: str, hukou_req: str, region_name: str, city: str) -> tuple[str, str]:
    if not hukou_req or "不限" in hukou_req:
        return "matched", ""
    if not user_hukou:
        return "review", f"岗位有户籍/生源要求（{hukou_req}），你尚未填写个人户籍"
    # 简单关键词比对（去掉“省”“市”）
    clean_user = user_hukou.replace("省", "").replace("市", "").strip()
    clean_req = hukou_req.replace("省", "").replace("市", "").strip()
    clean_region = (region_name or "").replace("省", "").replace("市", "")
    clean_city = (city or "").replace("市", "")

    if clean_user and (clean_user in clean_req or clean_req in clean_user):
        return "matched", ""
    if "本省" in hukou_req and clean_region and clean_region in clean_user:
        return "matched", ""
    if "本市" in hukou_req and clean_city and clean_city in clean_user:
        return "matched", ""
    return "review", f"户籍/生源可能受限（要求：{hukou_req}，你的户籍：{user_hukou}）"


def evaluate_position(position: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    """对单个岗位运行个人条件匹配，附加 match_status, match_reasons, review_reasons, fail_reasons。"""
    has_profile = any(
        bool(str(profile.get(k, "")).strip())
        for k in ("education", "major", "political_status", "fresh_grad", "work_exp", "hukou", "gender")
    )

    flags = position.get("extracted_flags")
    if isinstance(flags, str):
        try:
            flags = json.loads(flags)
        except Exception:
            flags = []
    elif not isinstance(flags, list):
        flags = []

    if not has_profile:
        return {
            **position,
            "extracted_flags": flags,
            "match_status": "all",
            "match_reasons": [],
            "review_reasons": [],
            "fail_reasons": [],
        }

    match_reasons: List[str] = []
    review_reasons: List[str] = []
    fail_reasons: List[str] = []

    # 1. 专业（结合考生最高学历精准提取对应分段的专业要求）
    m_status, m_msg = match_major(
        profile.get("major", ""),
        position.get("major_raw", ""),
        profile.get("education", ""),
    )
    if m_status == "matched" and m_msg:
        match_reasons.append(m_msg)
    elif m_status == "review":
        review_reasons.append(m_msg)
    else:
        fail_reasons.append(m_msg)

    # 2. 学历
    e_status, e_msg = _check_education(profile.get("education", ""), position.get("education", ""))
    if e_status == "unmatched":
        fail_reasons.append(e_msg)

    # 3. 政治面貌
    p_status, p_msg = _check_political(profile.get("political_status", ""), position.get("political_status", ""))
    if p_status == "unmatched":
        fail_reasons.append(p_msg)

    # 4. 应届生
    f_status, f_msg = _check_fresh_grad(profile.get("fresh_grad", ""), position.get("fresh_grad_req", ""))
    if f_status == "unmatched":
        fail_reasons.append(f_msg)

    # 5. 基层经历
    w_status, w_msg = _check_work_exp(profile.get("work_exp", ""), position.get("work_exp_req", ""))
    if w_status == "unmatched":
        fail_reasons.append(w_msg)

    # 6. 性别
    g_status, g_msg = _check_gender(profile.get("gender", ""), position.get("gender_req", ""), position.get("remark", ""))
    if g_status == "unmatched":
        fail_reasons.append(g_msg)
    elif g_status == "review":
        review_reasons.append(g_msg)

    # 7. 户籍
    h_status, h_msg = _check_hukou(
        profile.get("hukou", ""),
        position.get("hukou_req", ""),
        position.get("region_name", ""),
        position.get("city", ""),
    )
    if h_status == "review":
        review_reasons.append(h_msg)

    # 8. 备注里的证书/四六级等特殊要求提醒
    remark = position.get("remark", "") or ""
    user_certs = profile.get("certs", "") or ""
    if ("法考" in remark or "法律职业资格" in remark) and "法考" not in user_certs:
        review_reasons.append("备注要求法律职业资格证，请核对")
    if ("六级" in remark or "CET-6" in remark.upper()) and "六级" not in user_certs:
        review_reasons.append("备注要求英语六级，请核对")
    if ("注册会计师" in remark or "CPA" in remark.upper()) and "CPA" not in user_certs.upper():
        review_reasons.append("备注要求注册会计师(CPA)，请核对")

    if fail_reasons:
        status = "unmatched"
    elif review_reasons:
        status = "review"
    else:
        status = "matched"

    return {
        **position,
        "extracted_flags": flags,
        "match_status": status,
        "match_reasons": match_reasons,
        "review_reasons": review_reasons,
        "fail_reasons": fail_reasons,
    }
