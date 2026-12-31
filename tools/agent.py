"""放在她身边那台 Mac 上跑的小程序：聊天服务不在这台电脑上时，去问它要截图。

    python3 tools/agent.py                  # 默认 8790 端口
    CHECKUP_TOKEN=随便一串 python3 tools/agent.py

然后在跑聊天服务的那台电脑上设：
    CHECKUP_AGENT=http://<这台 Mac 的 Tailscale 名字>:8790
    CHECKUP_TOKEN=同一串

- 只有一个地址：GET /screen → 一张 JPEG。只用 Python 自带的库。
- 只该在 Tailscale 这种自己的私有网络里开，不要暴露到公网；设了 CHECKUP_TOKEN 就必须带对才给图。
- 第一次要给运行它的终端开「屏幕录制」权限。
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TOKEN = os.getenv("CHECKUP_TOKEN", "").strip()
PORT = int(os.getenv("PORT", "8790"))


def screen() -> bytes:
    tmp = Path(tempfile.gettempdir()) / f"agent_{uuid.uuid4().hex[:6]}.jpg"
    try:
        p = subprocess.run(["/usr/sbin/screencapture", "-x", "-t", "jpg", str(tmp)], capture_output=True, timeout=20)
        if p.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 2000:
            raise RuntimeError("没截到，多半是还没给「屏幕录制」权限")
        return tmp.read_bytes()
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str = "text/plain; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if TOKEN and self.headers.get("X-Token") != TOKEN:
            return self._send(403, "token 不对".encode())
        if self.path != "/screen":
            return self._send(404, "只有 /screen".encode())
        try:
            self._send(200, screen(), "image/jpeg")
        except Exception as e:  # noqa: BLE001
            self._send(500, str(e).encode())

    def log_message(self, fmt, *args) -> None:
        print("[agent]", self.address_string(), fmt % args)


if __name__ == "__main__":
    print(f"[agent] 在 {PORT} 端口等着；{'要 token' if TOKEN else '没设 token（只在私有网络里这样用）'}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
