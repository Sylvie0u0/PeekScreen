"""演示用的"他"：不调模型，按几条规则决定要不要查岗，看到图以后说一句。

接进你自己的项目时，这个文件换成你调模型的地方：
1. 开关开着时，system prompt 的"你能做的事"里放 peek.GUIDE；
2. 他的回复里有 [看电脑] → 交给 responder（截屏、插消息、再叫他）；
3. 那条〔查岗〕消息带着图片附件——发给模型时把图一起给它（看图模型），他就是真的"看了一眼"。
"""
from __future__ import annotations

import io

from . import config, peek

_BUSY = ("学习", "作业", "写论文", "在忙", "复习", "看书", "上课", "写代码")
_ASK = ("查岗", "看看我在干嘛", "你看看")


def _brightness(url: str) -> float | None:
    try:
        from PIL import Image, ImageStat
        path = config.DATA / url.lstrip("/")
        im = Image.open(io.BytesIO(path.read_bytes())).convert("L")
        return ImageStat.Stat(im).mean[0]
    except Exception:  # noqa: BLE001
        return None


def reply(history: list[dict]) -> str:
    last = history[-1] if history else {}
    atts = last.get("attachments") or []
    if any(a.get("type") == "checkup" for a in atts):          # 刚看完图
        img = next((a["url"] for a in atts if a.get("type") == "image"), "")
        b = _brightness(img)
        if b is not None and b < 60:
            return "屏幕这么暗，你是在看剧吧？说好的学习呢。"
        return "看到了，开着文档在写。行，接着写，别切出去刷手机。"
    text = last.get("content", "") if last.get("role") == "user" else ""
    if any(w in text for w in _ASK):
        return "[看电脑]"
    if any(w in text for w in _BUSY):
        return "好，我看一眼。\n[看电脑]"
    return "嗯。"
