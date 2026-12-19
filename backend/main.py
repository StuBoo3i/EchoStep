import asyncio
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile

from . import audio, evaluator
from .schemas import Report, words

TOKEN = secrets.token_hex(24)
jobs = {}
workers = {}
queue = asyncio.Lock()


@asynccontextmanager
async def lifespan(app):
    yield
    pending = list(workers.values())
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.headers.get("host", "")
    origin = request.headers.get("origin")
    api = request.url.path.startswith("/api/")
    needs_token = api and request.url.path != "/api/session"
    if (host.split(":")[0] not in {"127.0.0.1", "localhost"}
            or origin and origin != f"http://{host}"
            or request.headers.get("sec-fetch-site") == "cross-site"
            or needs_token and request.headers.get("x-session") != TOKEN):
        return JSONResponse({"detail": "请从本机页面重新打开练习。"}, 403)
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 9 or int(size) > audio.LIMIT + 16384:
            return JSONResponse({"detail": "请求过大，请上传 10 MB 以内的录音。"}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'")
    return response


@app.get("/api/session")
def session():
    return {"token": TOKEN, "cli": bool(evaluator.cli())}


async def work(job, data):
    try:
        async with queue:
            job["status"] = "running"
            mp3, gaps = await audio.prepare(data)
            job["result"] = await evaluator.evaluate(mp3, job["reference"], job["detailed"], gaps)
            job["status"] = "completed"
    except TimeoutError:
        job.update(status="failed", error="处理超时，录音仍在，可手动重试。")
    except ValueError as exc:
        job.update(status="failed", error=str(exc) if type(exc) is ValueError else "评测响应格式错误。")
    except Exception:
        job.update(status="failed", error=evaluator.UNAVAILABLE)


def finish(key):
    workers.pop(key, None)
    asyncio.get_running_loop().call_later(600, jobs.pop, key, None)


@app.post("/api/attempts", status_code=202)
async def submit(request: Request, key: UUID, practice: UUID, detailed: bool = False):
    async with request.form(max_files=1, max_fields=1, max_part_size=4096) as form:
        file = form.get("audio")
        reference = str(form.get("reference", "")).strip()
        if not isinstance(file, UploadFile) or not words(reference) or len(reference) > 500:
            raise HTTPException(422, "请提交录音和最多 500 字的英文原文。")
        data = await file.read(audio.LIMIT + 1)
    if not 0 < len(data) <= audio.LIMIT:
        raise HTTPException(413, "音频为空或超过 10 MB。")
    for job in jobs.values():
        if job["key"] == key and job["practice"] == practice:
            return {"id": job["id"]}
    if len(workers) >= 4:
        raise HTTPException(429, "本机评测队列已满，请稍后再试。")
    uid = uuid4().hex
    jobs[uid] = dict(id=uid, key=key, practice=practice, reference=reference,
                     status="queued", detailed=detailed)
    task = workers[uid] = asyncio.create_task(work(jobs[uid], data))
    task.add_done_callback(lambda _: finish(uid))
    return {"id": uid}


@app.get("/api/attempts/{uid}")
async def status(uid: str):
    if uid not in jobs:
        raise HTTPException(404, "评测已过期，请重新提交。")
    return jobs[uid]


@app.delete("/api/attempts/{uid}")
async def cancel(uid: str):
    if uid in workers:
        workers[uid].cancel()
    if uid in jobs:
        jobs[uid].update(status="cancelled", result=None)
    return {"status": "cancelled"}


@app.post("/api/import")
def import_report(report: Report, reference: str = Body(max_length=500)):
    tokens = words(reference)
    if not tokens or len(reference) > 500:
        raise HTTPException(422, "请先选择英文句子。")
    try:
        return {**report.check(tokens).model_dump(), "reference": reference}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


dist = Path(__file__).resolve().parents[1] / "frontend/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True))
