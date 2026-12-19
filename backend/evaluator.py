"""One isolated, tool-free Codex CLI session per listening pass."""
import asyncio
import base64
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

from .schemas import Blind, SpokenReport, words

PROMPT = Path(__file__).with_name("pronunciation.md").read_text("utf-8")
UNAVAILABLE = "无法启用隔离评测，请检查 Codex CLI 版本与登录状态。仍可试听或导入报告。"


def cli():
    if os.name == "nt":
        npm = Path(os.environ["APPDATA"]) / "npm/node_modules/@openai/codex/node_modules/@openai"
        return next(npm.glob("codex-win32-*/vendor/*/bin/codex.exe"), shutil.which("codex.exe"))
    return shutil.which("codex")


async def _session(proc, audio, task, schema):
    async def send(method, params, seq=None):
        msg = {"method": method, "params": params}
        if seq:
            msg["id"] = seq
        proc.stdin.write(json.dumps(msg).encode() + b"\n")
        await proc.stdin.drain()
        while seq:
            event = await receive()
            if event.get("id") == seq:
                return event["result"]

    async def receive():
        line = await proc.stdout.readline()
        if not line:
            raise ValueError(UNAVAILABLE)
        event = json.loads(line)
        if "error" in event or ("id" in event and "method" in event):
            raise ValueError(UNAVAILABLE)
        return event

    await send("initialize", {"clientInfo": {"name": "echostep", "version": "0.1"},
                              "capabilities": {"experimentalApi": True}}, 1)
    await send("initialized", {})
    session = await send("thread/start", {
        "isolatedDynamicTools": True, "dynamicTools": [], "environments": [],
        "ephemeral": True, "sandbox": "read-only", "approvalPolicy": "never",
        "baseInstructions": "You are an English listening coach. Never use tools.",
        "developerInstructions": PROMPT,
    }, 2)
    if not (session.get("isolatedDynamicTools") is True and session["thread"].get("ephemeral")
            and session["sandbox"] == {"type": "readOnly", "networkAccess": False}
            and session["approvalPolicy"] == "never"):
        raise ValueError(UNAVAILABLE)
    await send("turn/start", {
        "threadId": session["thread"]["id"], "effort": "low", "outputSchema": schema.model_json_schema(),
        "input": [{"type": "text", "text": json.dumps(task, ensure_ascii=False)},
                  {"type": "audio", "url": "data:audio/mpeg;base64," + base64.b64encode(audio).decode()}],
    }, 3)
    heard, answer = False, ""
    while True:
        event = await receive()
        params = event.get("params", {})
        if event.get("method") == "item/completed":
            item = params["item"]
            if item["type"] == "userMessage":
                heard = any(part["type"] == "audio" for part in item["content"])
            elif item["type"] == "agentMessage":
                answer = item["text"]
        if event.get("method") == "turn/completed":
            if not heard or params["turn"]["status"] != "completed" or not answer:
                raise ValueError("未收到有效的音频评测，请检查网络、登录与可用额度。")
            try:
                return schema.model_validate_json(answer)
            except ValidationError:
                raise ValueError("评测报告格式异常，请重试。") from None


async def listen(audio, task, schema):
    exe = cli()
    if not exe:
        raise ValueError(UNAVAILABLE)
    with TemporaryDirectory(prefix="echostep-") as folder:
        proc = await asyncio.create_subprocess_exec(
            exe, "app-server", "--log-dir", folder, cwd=folder, limit=16 * 1024**2,
            stdin=-1, stdout=-1, stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            async with asyncio.timeout(90):
                return await _session(proc, audio, task, schema)
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.communicate()


async def evaluate(audio: bytes, reference: str, detailed: bool, gaps=()):
    tokens = words(reference)
    task = {"task": "评测", "reference": reference, "tokens": dict(enumerate(tokens)),
            "quietSpans": gaps}
    if detailed:
        blind = await listen(audio, {"task": "盲听"}, Blind)
        task["blind"] = blind.model_dump()
    report = await listen(audio, task, SpokenReport)
    return {**report.check(tokens).model_dump(), "reference": reference, "blind": task.get("blind")}
