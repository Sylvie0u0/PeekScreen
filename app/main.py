"""演示站入口（Starlette）。启动：uvicorn app.main:app --port 8000"""
from __future__ import annotations

import json
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import config, db, peek, responder


async def body_json(request: Request) -> dict:
    try:
        d = await request.json()
        return d if isinstance(d, dict) else {}
    except (json.JSONDecodeError, ValueError):
        return {}


def state() -> dict:
    return {"messages": db.messages(), "enabled": peek.enabled(), "label": peek.SETTING_LABEL}


async def index(request: Request):
    return FileResponse(config.WEB / "index.html", headers={"Cache-Control": "no-cache"})


async def get_state(request: Request):
    return JSONResponse(state())


async def send(request: Request):
    text = str((await body_json(request)).get("text") or "").strip()[:1000]
    if not text:
        return JSONResponse({"error": "说点什么吧"}, status_code=400)
    db.add_message("user", text)
    await responder.respond()
    return JSONResponse(state())


async def set_enabled(request: Request):
    peek.set_enabled(bool((await body_json(request)).get("on")))
    return JSONResponse(state())


async def reset(request: Request):
    with db._lock:
        db.conn().execute("DELETE FROM messages")
        db.conn().commit()
    peek.forget_last()
    return JSONResponse(state())


@asynccontextmanager
async def lifespan(app):
    db.init()
    config.UPLOADS.mkdir(parents=True, exist_ok=True)
    yield


routes = [
    Route("/", index),
    Route("/api/state", get_state),
    Route("/api/send", send, methods=["POST"]),
    Route("/api/enabled", set_enabled, methods=["POST"]),
    Route("/api/reset", reset, methods=["POST"]),
    Mount("/static", StaticFiles(directory=config.WEB), name="static"),
    Mount("/uploads", StaticFiles(directory=config.UPLOADS, check_dir=False), name="uploads"),
]

app = Starlette(routes=routes, lifespan=lifespan)
