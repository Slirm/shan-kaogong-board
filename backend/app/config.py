import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "kaogong-admin-2026")
SECRET_KEY = os.getenv("SECRET_KEY", "kaogong-dev-secret-key-please-change")

_raw_db = os.getenv("DB_PATH", "./data/kaogong.db")
DB_PATH = str((BASE_DIR / _raw_db).resolve()) if not os.path.isabs(_raw_db) else _raw_db

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]

TARGET_REGIONS = [
    {"code": "guokao", "name": "国家公务员", "short": "国考", "portal_url": "http://bm.scs.gov.cn/"},
    {"code": "zhejiang", "name": "浙江省", "short": "浙江", "portal_url": "http://zjks.rlsbt.zj.gov.cn/"},
    {"code": "guangdong", "name": "广东省", "short": "广东", "portal_url": "https://www.gdzz.gov.cn/"},
    {"code": "jiangsu", "name": "江苏省", "short": "江苏", "portal_url": "https://jshrss.jiangsu.gov.cn/col/col57253/"},
    {"code": "shanghai", "name": "上海市", "short": "上海", "portal_url": "https://rsj.sh.gov.cn/"},
    {"code": "shandong", "name": "山东省", "short": "山东", "portal_url": "https://www.dtdjzx.gov.cn/"},
    {"code": "sichuan", "name": "四川省", "short": "四川", "portal_url": "https://www.scpta.com.cn/"},
    {"code": "henan", "name": "河南省", "short": "河南", "portal_url": "http://www.hnrsks.com/"},
    {"code": "hainan", "name": "海南省", "short": "海南", "portal_url": "https://ea.hainan.gov.cn/ywdt/gwyks/"},
]
