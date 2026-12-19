"""Offline regression tests. No microphone, personal recordings or CLI calls."""
import asyncio
import io
import time
import wave
from array import array
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import audio, evaluator, main
from backend.schemas import Blind, Report, SpokenReport, words


@pytest.fixture
def client():
    main.jobs.clear()
    main.queue = asyncio.Lock()
    with TestClient(main.app, base_url="http://127.0.0.1") as http:
        http.headers["x-session"] = http.get("/api/session").json()["token"]
        yield http


def test_local_access(client):
    assert client.get("/api/session", headers={"Origin": "https://other.test"}).status_code == 403
    assert client.get("/api/session", headers={"Host": "other.test"}).status_code == 403
    assert client.get("/api/attempts/no", headers={"X-Session": ""}).status_code == 403
    assert client.get("/api/attempts/no").status_code == 404


def test_word_positions(client):
    reference = "Let's go, go!"
    assert words(reference) == ["Let's", "go", "go"]
    point = dict(wordIndex=2, word="go", ipa="", category="review", observation="听感",
                 suggestion="建议", practice="练习")
    report = dict(quality="clear", summary="总结", feedback=[point])
    payload = {"reference": reference, "report": report}
    assert client.post("/api/import", json=payload).json()["feedback"][0]["wordIndex"] == 2
    for invalid in [[point, point], [dict(point, wordIndex=0)], [dict(point, wordIndex=3)],
                    [dict(point, score=91)], [dict(point, suggestion="")]]:
        report["feedback"] = invalid
        assert client.post("/api/import", json=payload).status_code == 422


def test_quiet_spans_ignore_edges_and_short_dips():
    frame = audio.FRAME // 2
    speech = array("h", [2000] * frame * 10)
    quiet = array("h", [0] * frame * 10)
    assert audio.quiet_spans(quiet + speech + quiet + speech + quiet) == [(0.6, 0.9)]
    assert audio.quiet_spans(speech + quiet[:frame*3] + speech) == []
    assert audio.quiet_spans(quiet) == []


def test_flow_positions_and_import(client):
    point = dict(start=3, end=5, phrase="pick it up", skill="linking", status="review",
                 observation="词组中间有停顿", suggestion="先慢读", practice="pick‿it‿up")
    report = dict(quality="clear", summary="复听第二组", feedback=[], flow=[point])
    body = {"reference": "Pick it up, pick it up.", "report": report}
    assert client.post("/api/import", json=body).json()["flow"] == [point]
    for wrong in ([point, point], [dict(point, start=5)], [dict(point, end=6)],
                  [dict(point, phrase="pick me up")], [dict(point, skill="unknown")]):
        report["flow"] = wrong
        assert client.post("/api/import", json=body).status_code == 422


def test_new_reports_require_flow_only_for_clear_phrases():
    result = SpokenReport(quality="clear", summary="清晰", feedback=[], flow=[])
    result.check(["Yes"])
    with pytest.raises(ValueError, match="语流"):
        result.check(["Oh", "yes"])
    result.quality = "unclear"
    result.check(["Oh", "yes"])


def test_blind_pass_has_no_text_or_pause_hints(monkeypatch):
    blind = Blind(transcript="Go on", hearing="清楚", transitions="两词连贯", prosody="后重")
    report = SpokenReport(quality="clear", summary="保持", feedback=[], flow=[
        dict(start=0, end=1, phrase="Go on", skill="linking", status="natural",
             observation="顺畅", suggestion="保持", practice="Go‿on")])
    listen = AsyncMock(side_effect=[blind, report])
    monkeypatch.setattr(evaluator, "listen", listen)
    result = asyncio.run(evaluator.evaluate(b"audio", "Go on.", True, [(0.3, 0.6)]))
    first, second = listen.await_args_list
    assert first.args == (b"audio", {"task": "盲听"}, Blind)
    assert second.args[1]["quietSpans"] == [(0.3, 0.6)]
    assert result["blind"]["transitions"] == "两词连贯"
    assert result["feedback"] == [] and result["flow"][0]["status"] == "natural"


def wav(seconds, sample=b"\0\0"):
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setparams((1, 2, 16000, 0, "NONE", ""))
        file.writeframes(sample * 16000 * seconds)
    return output.getvalue()


@pytest.mark.parametrize("data,reason", [(b"invalid", "解码"), (wav(1), "语音"),
                                          (wav(31), "30 秒"), (wav(1, b"\xff\x7f"), "失真")])
def test_bad_audio(data, reason):
    with pytest.raises(ValueError, match=reason):
        asyncio.run(audio.prepare(data))


def test_isolation_required_before_audio():
    # A CLI that ignores isolatedDynamicTools must never receive a recording.
    reader = SimpleNamespace(readline=AsyncMock(side_effect=[
        b'{"id":1,"result":{}}', b'{"id":2,"result":{}}']))
    writer = io.BytesIO()
    writer.drain = AsyncMock()
    fake = SimpleNamespace(stdin=writer, stdout=reader)
    with pytest.raises(ValueError, match="隔离"):
        asyncio.run(evaluator._session(fake, b"private", {}, Report))
    assert b"turn/start" not in writer.getvalue()


def submit(client, params):
    res = client.post("/api/attempts", params=params, data={"reference": "Tea."},
                      files={"audio": ("unsafe/name", b"audio")})
    assert res.status_code == 202
    return "/api/attempts/" + res.json()["id"]


def test_cancel_and_deduplicate(client, monkeypatch):
    monkeypatch.setattr(audio, "prepare", AsyncMock(return_value=(b"ok", [])))
    monkeypatch.setattr(evaluator, "evaluate", lambda *_: asyncio.sleep(60))
    params = {"key": uuid4(), "practice": uuid4()}
    url = submit(client, params)
    assert submit(client, params) == url
    assert client.get(url).json()["status"] == "running"
    second = submit(client, dict(params, key=uuid4()))
    assert client.get(second).json()["status"] == "queued"
    for path in (second, url):
        client.delete(path)
        assert client.get(path).json()["status"] == "cancelled"


@pytest.mark.parametrize("timeout", [True, False])
def test_worker_result(client, monkeypatch, timeout):
    monkeypatch.setattr(audio, "prepare", AsyncMock(return_value=(b"ok", [])))
    mock = AsyncMock(return_value={"summary": "ok"}, side_effect=TimeoutError if timeout else None)
    monkeypatch.setattr(evaluator, "evaluate", mock)
    url = submit(client, {"key": uuid4(), "practice": uuid4()})
    for _ in range(30):
        job = client.get(url).json()
        if job["status"] in {"completed", "failed"}:
            break
        time.sleep(.01)
    assert job["status"] == ("failed" if timeout else "completed")
    assert mock.await_count == 1
    if timeout:
        assert "超时" in job["error"]
    else:
        assert job["result"]["summary"] == "ok"
