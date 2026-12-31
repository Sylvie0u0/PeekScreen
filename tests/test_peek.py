"""跑法：python tests/test_peek.py"""
from __future__ import annotations

import asyncio
import io
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["CHECK_GAP"] = "600"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from app import config, db, peek, responder  # noqa: E402
from app.main import app  # noqa: E402


def jpg(color=(240, 240, 240), size=(2880, 1800)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


def fresh():
    with db._lock:
        db.conn().execute("DELETE FROM messages")
        db.conn().execute("DELETE FROM kv")
        db.conn().commit()
    peek.forget_last()


def test_marker():
    assert peek.want("好，我看一眼。\n[看电脑]") and peek.want("[ 看电脑 ]")
    assert not peek.want("看电脑") and peek.strip("好\n[看电脑]") == "好"


def test_run_success_shrinks_and_marks():
    with TestClient(app):
        fresh()
        row = peek.run(lambda: peek.shrink(jpg()))
        assert row["role"] == "user" and row["content"].startswith("〔查岗〕")
        kinds = [a["type"] for a in row["attachments"]]
        assert kinds == ["image", "checkup"]
        saved = config.DATA / row["attachments"][0]["url"].lstrip("/")
        assert max(Image.open(saved).size) == 1280                 # 缩到最长边 1280


def test_gap_and_failure_does_not_count():
    with TestClient(app):
        fresh()

        def boom():
            raise RuntimeError("没截到，多半是还没给「屏幕录制」权限")
        r = peek.run(boom)
        assert r["role"] == "note" and "屏幕录制" in r["content"]
        r = peek.run(lambda: jpg())                                   # 失败不算一次：马上能再截
        assert r["role"] == "user"
        r = peek.run(lambda: jpg())                                   # 10 分钟内第二次：不截
        assert r["role"] == "note" and "10 分钟内看过了" in r["content"]


def test_switch_off():
    with TestClient(app) as c:
        fresh()
        c.post("/api/enabled", json={"on": False})
        assert not peek.enabled()
        r = peek.run(lambda: jpg())
        assert r["role"] == "note" and "关着" in r["content"]
        c.post("/api/enabled", json={"on": True})
        assert peek.enabled()


def test_he_asks_then_looks_then_talks():
    with TestClient(app):
        fresh()
        db.add_message("user", "我在学习")
        msg = asyncio.run(responder.respond(auto_look=False))
        assert msg["content"] == "好，我看一眼。"                    # 暗号洗掉了
        asyncio.run(responder.look(lambda: jpg()))
        roles = [m["role"] for m in db.messages()]
        assert roles == ["user", "assistant", "user", "assistant"]  # 她 / 他 / 〔查岗〕/ 他看图说话
        assert "开着文档" in db.messages()[-1]["content"]
        peek.forget_last()
        asyncio.run(responder.look(lambda: jpg((10, 10, 20))))       # 很暗的屏幕
        assert "看剧" in db.messages()[-1]["content"]


def test_agent_mode():
    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.headers.get("X-Token") != "abc":
                self.send_response(403); self.end_headers(); self.wfile.write(b"no"); return
            body = jpg()
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        config.AGENT, config.AGENT_TOKEN = f"http://127.0.0.1:{srv.server_port}", "abc"
        assert max(Image.open(io.BytesIO(peek.capture())).size) == 1280
        config.AGENT_TOKEN = "wrong"
        try:
            peek.capture()
            raise AssertionError("应该报错")
        except RuntimeError as e:
            assert "403" in str(e)
    finally:
        config.AGENT, config.AGENT_TOKEN = "", ""
        srv.shutdown()


def test_fake_capture_and_api():
    with TestClient(app) as c:
        fresh()
        config.FAKE = True
        try:
            assert Image.open(io.BytesIO(peek.capture())).size == (1280, 800)
        finally:
            config.FAKE = False
        assert c.post("/api/send", json={"text": ""}).status_code == 400
        s = c.get("/api/state").json()
        assert set(s) == {"messages", "enabled", "label"}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("全部通过 ✓")
