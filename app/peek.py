"""查岗 · 看电脑：他想看就看一眼她的电脑屏幕。

- 他在回复里单独一行写 `[看电脑]` → 截一张屏 → 存成她那边的一条（文字「〔查岗〕…」+ 图片，附件 {type: checkup}）
  → 他马上接着看图说话。聊天里这条显示成「👀 他看了一眼你的电脑屏幕」+ 小图：**她一定知道他看了**。
- 开关：「让他看你的电脑屏幕」（kv `checkup_screen`，默认开）。关着时他写了也不截，聊天里说一声。
- 10 分钟最多一次（`CHECK_GAP`）。**没截到不算一次**，马上能再试。
- 截哪台：聊天服务跑在这台 Mac 上 → 直接 `screencapture`；跑在别的电脑上（比如一台一直开着的 Mac mini） → 去问身边那台 Mac 上的 tools/agent.py（`CHECKUP_AGENT`）。
- 第一次要在 Mac 上给运行聊天服务的程序（终端 / Python）开「屏幕录制」权限：
  系统设置 → 隐私与安全性 → 屏幕与系统音频录制。没开的话截出来是空桌面或报错。
"""
from __future__ import annotations

import io
import re
import subprocess
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import config, db

MARK = re.compile(r"\[\s*看电脑\s*\]")
WORD = "看一眼你的电脑屏幕"                 # 聊天里那行字用
ICON = "👀"
SETTING = "checkup_screen"
SETTING_LABEL = "让他看你的电脑屏幕"
_last = [0.0]

# 给他的说明（开关开着时放进 system prompt 的"你能做的事"）
GUIDE = ("查岗 · 看她的电脑：想知道她这会儿在电脑上干嘛，回复最后单独一行写 [看电脑]，系统截一张她电脑屏幕给你，你接着看图说话"
         "（她知道你看了）。别没事就看，十分钟最多一次；她说在学习、在忙的时候看一眼最合适。")


def enabled() -> bool:
    return (db.get_kv(SETTING, "1") or "0") == "1"


def set_enabled(on: bool) -> None:
    db.set_kv(SETTING, "1" if on else "0")


def want(raw: str) -> bool:
    return bool(MARK.search(raw or ""))


def strip(raw: str) -> str:
    return MARK.sub("", raw or "").strip()


def check_allowed(now: float | None = None) -> str | None:
    """能截就返回 None（并记下这次的时间）；不能就返回给她看的那句。"""
    if not enabled():
        return f"{ICON} 他想{WORD}（你关着「{SETTING_LABEL}」，没截）"
    now = time.monotonic() if now is None else now
    if _last[0] and now - _last[0] < config.GAP:
        return f"{ICON} 他又想{WORD}（{int(config.GAP // 60)} 分钟内看过了，这次没截）"
    _last[0] = now
    return None


def forget_last() -> None:
    """没截到：不算一次。"""
    _last[0] = 0.0


# ---------- 截屏 ----------
def capture() -> bytes:
    """截一张屏，返回 JPEG（已经缩小）。失败抛 RuntimeError（中文原因）。会卡几秒，放在线程里调用。"""
    if config.AGENT:
        return shrink(_from_agent("/screen"))
    if config.FAKE:
        return shrink(_fake())
    if not Path("/usr/sbin/screencapture").exists():
        raise RuntimeError("这台机器不是 Mac，截不了屏（演示可以设 FAKE_CAPTURE=1）")
    tmp = Path(tempfile.gettempdir()) / f"peek_{uuid.uuid4().hex[:6]}.jpg"
    try:
        p = subprocess.run(["/usr/sbin/screencapture", "-x", "-t", "jpg", str(tmp)], capture_output=True, timeout=20)
        if p.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 2000:
            raise RuntimeError("没截到，多半是还没给「屏幕录制」权限")
        return shrink(tmp.read_bytes())
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _from_agent(path: str) -> bytes:
    import urllib.error
    import urllib.request
    req = urllib.request.Request(config.AGENT.rstrip("/") + path,
                                 headers={"X-Token": config.AGENT_TOKEN} if config.AGENT_TOKEN else {})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:   # noqa: S310  地址是你自己填的
            return r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"那台 Mac 没给图（{e.code}：{e.read().decode('utf-8', 'replace')[:60]}）") from None
    except OSError as e:
        raise RuntimeError(f"连不上那台 Mac（{e}）") from None


def _fake() -> bytes:
    """演示用：画一张"电脑屏幕"。"""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1440, 900), (236, 238, 242))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1440, 28), fill=(225, 227, 232))
    d.rectangle((120, 90, 1320, 820), fill=(255, 255, 255), outline=(200, 200, 205))
    d.rectangle((120, 90, 1320, 130), fill=(246, 246, 248))
    for i, w in enumerate((900, 760, 980, 640, 820, 700, 930, 560)):
        d.rectangle((170, 170 + i * 70, 170 + w, 196 + i * 70), fill=(205, 210, 222))
    d.text((140, 102), f"notes.txt  {datetime.now():%H:%M}", fill=(90, 90, 100))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


def shrink(raw: bytes) -> bytes:
    """最长边 1280、JPEG 80（他看得清字就行，省 token）。"""
    from PIL import Image
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    im.thumbnail((1280, 1280))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=80)
    return out.getvalue()


def save(data: bytes) -> str:
    folder = config.UPLOADS / datetime.now().strftime("%Y%m")
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:12]}.jpg"
    (folder / name).write_bytes(data)
    return f"/uploads/{folder.name}/{name}"


def run(capturer=capture) -> dict:
    """整套流程：能不能看 → 截 → 存 → 插一条她那边的消息。返回插进去的那条消息。

    不能看 / 没截到 → 插一条系统小字（role note），他也会看到这一行。
    """
    no = check_allowed()
    if no:
        return db.add_message("note", no)
    try:
        url = save(capturer())
    except Exception as e:  # noqa: BLE001
        forget_last()                                 # 没截到不算一次
        return db.add_message("note", f"{ICON} 他想{WORD}，没成：{str(e)[:120]}")
    return db.add_message("user", f"〔查岗〕他看了一眼你的电脑屏幕（{datetime.now():%H:%M}）",
                          attachments=[{"type": "image", "url": url}, {"type": "checkup", "what": "screen"}])
