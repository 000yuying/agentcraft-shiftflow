"""從 JSON 產生班表；只輸出 stdout，不覆寫任何輸入或產品資料。"""
import argparse
import json
import sys
from pathlib import Path
from .scheduling import solve_schedule


def main():
    parser = argparse.ArgumentParser(description="ShiftFlow 獨立排班：單日最多一班、可用班別與班數上限")
    parser.add_argument("input", type=Path, help="合成需求 JSON 檔")
    args = parser.parse_args()
    try:
        if args.input.stat().st_size > 1_000_000:
            raise ValueError("輸入檔案不得超過 1 MB")
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        result = solve_schedule(payload)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        message = str(error) if isinstance(error, ValueError) and not isinstance(error, json.JSONDecodeError) else "無法讀取有效排班 JSON，請檢查檔案與格式。"
        print(json.dumps({"status": "invalid", "message": message}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "feasible" else 1


if __name__ == "__main__":
    raise SystemExit(main())
