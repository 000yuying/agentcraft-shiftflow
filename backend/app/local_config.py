"""本機入口設定；啟動、來源檢查與驗收共用，不新增套件。"""
import os
from pathlib import Path
import shlex

BACKEND = Path(__file__).resolve().parents[1]
DEFAULT_APP_PORT = 8110


def app_port(env_file=None):
    value = os.environ.get("APP_PORT")
    if value is None:
        path = Path(env_file) if env_file is not None else BACKEND / ".env"
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                key, separator, raw = line.removeprefix("export ").partition("=")
                if separator and key.strip() == "APP_PORT":
                    parts = shlex.split(raw, comments=True)
                    if len(parts) != 1:
                        raise ValueError("APP_PORT 必須是 1 至 65535 的整數")
                    value = parts[0]
    if value is None:
        return DEFAULT_APP_PORT
    if not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= 65535:
        raise ValueError("APP_PORT 必須是 1 至 65535 的整數")
    return int(value)


def base_url():
    return f"http://127.0.0.1:{app_port()}"


def public_url():
    """對外網址（例如 https://shiftflow.<網域>）；Tunnel 後面的部署才需要設定。"""
    return os.environ.get("SHIFTFLOW_PUBLIC_URL", "").strip().rstrip("/")


def allowed_origins():
    port = app_port()
    return {f"http://{host}:{port}" for host in ("127.0.0.1", "localhost")}


def valid_origin(request):
    origin = request.headers.get("origin")
    if origin is None:
        return True
    # 經 Tunnel 時應用程式看到的是內部 http 連線，因此對外網址只比對設定值。
    if public_url() and origin == public_url():
        return True
    return origin in allowed_origins() and origin == f"{request.url.scheme}://{request.url.netloc}"


if __name__ == "__main__":
    print(base_url())
