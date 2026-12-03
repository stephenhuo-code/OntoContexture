"""007 集群测试共用：像浏览器一样登录后经 BFF 使用页面助手，等待一轮完成。"""

import json
import time
from typing import Any

import httpx

BASE = "/bff/v1/assistant/sessions"
PROXY = "/bff/v1/agent/omnigent"
TURN_TIMEOUT = 420


def status(app: httpx.Client, sid: str) -> str:
    return next((s["status"] for s in app.get(BASE).json()["items"] if s["session_id"] == sid), "")


def wait_turn(app: httpx.Client, sid: str, users: int) -> list[dict[str, Any]]:
    """等到第 users 条用户消息之后出现回答且会话不再运行。"""
    deadline = time.monotonic() + TURN_TIMEOUT
    items: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        items = app.get(f"{BASE}/{sid}/items").json()["items"]
        user_idx = [i for i, it in enumerate(items) if it["raw"].get("role") == "user"]
        answered = len(user_idx) >= users and any(
            it["raw"].get("role") == "assistant" for it in items[user_idx[users - 1] :]
        )
        if answered and status(app, sid) != "running":
            return items
        time.sleep(5)
    raise AssertionError(f"会话 {sid} 在 {TURN_TIMEOUT} 秒内没有完成")


def calls(items: list[dict[str, Any]], suffix: str) -> list[dict[str, Any]]:
    return [
        it["raw"]
        for it in items
        if it["type"] == "function_call" and str(it["raw"].get("name", "")).endswith(suffix)
    ]


def outputs(items: list[dict[str, Any]]) -> dict[str, str]:
    return {
        str(it["raw"].get("call_id")): str(it["raw"].get("output"))
        for it in items
        if it["type"] == "function_call_output"
    }


def answer(items: list[dict[str, Any]]) -> str:
    texts = [it["raw"].get("content") for it in items if it["raw"].get("role") == "assistant"]
    return json.dumps(texts[-1], ensure_ascii=False) if texts else ""
