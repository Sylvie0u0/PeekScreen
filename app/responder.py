"""她发消息 → 他回 → 回复里有 [看电脑] → 截屏（在线程里）→ 插一条〔查岗〕→ 再叫他看图说话。"""
from __future__ import annotations

import asyncio

from . import bot, db, peek


async def respond(auto_look: bool = True) -> dict | None:
    """叫他说一次话。返回他的那条消息（只写了暗号就没有气泡，返回 None）。
    auto_look=False：他写了 [看电脑] 也先不去截（测试里自己调 look）。"""
    raw = bot.reply(db.messages(30))
    text = peek.strip(raw)
    msg = db.add_message("assistant", text) if text else None
    if auto_look and peek.want(raw):
        asyncio.create_task(look())
    return msg


async def look(capturer=None) -> dict:
    """截屏那一步会卡几秒：放进线程，不卡住别的请求。截到了就再叫他一次（他看图说话）。"""
    row = await asyncio.to_thread(peek.run, capturer or peek.capture)
    if row["role"] == "user":            # 截到了：〔查岗〕那条已经插进去，叫他看
        await respond(auto_look=False)
    return row
