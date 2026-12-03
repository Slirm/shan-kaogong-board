"""
命令行一键导入某省原始职位表（支持目录、单个 .xls/.xlsx 或 .zip 压缩包）：
用法示例：
  python scripts/import_province.py jiangsu 2027 省考 "E:\原始职位表\江苏2027"
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.table_cleaner import import_cleaned_to_db


def main():
    ap = argparse.ArgumentParser(description="将某省官方职位表（xls/xlsx/zip/目录）清洗合并并直灌看板数据库")
    ap.add_argument("region_code", help="地区代码：guokao/zhejiang/guangdong/jiangsu/shanghai/shandong/sichuan/henan/hainan")
    ap.add_argument("exam_year", type=int, help="招考年份，如 2027")
    ap.add_argument("exam_type", default="省考", help="招考类型：国考/省考/选调")
    ap.add_argument("paths", nargs="+", help="文件、zip 压缩包或目录路径")
    ap.add_argument("--append", action="store_true", help="追加模式（默认覆盖该地区旧数据）")
    args = ap.parse_args()

    res = import_cleaned_to_db(
        paths=args.paths,
        region_code=args.region_code,
        exam_year=args.exam_year,
        exam_type=args.exam_type,
        replace_existing=not args.append,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
