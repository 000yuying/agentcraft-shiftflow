"""使用目前 Python 隔離環境啟動本機服務。"""
import os
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app.local_config import app_port


def main():
    import uvicorn
    port = app_port()
    # 固定本次程序的設定，避免執行途中編輯環境檔改變來源限制。
    os.environ["APP_PORT"] = str(port)
    os.chdir(BACKEND)
    uvicorn.run("app.main:app", host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
