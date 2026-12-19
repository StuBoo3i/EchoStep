"""Only pipe audio bytes through FFmpeg. Never use an upload's name or path."""
import asyncio
from array import array
from itertools import groupby

import webrtcvad
from imageio_ffmpeg import get_ffmpeg_exe

LIMIT = 10 * 1024 * 1024
RATE = 16000
FRAME = RATE * 2 * 30 // 1000


async def _convert(data: bytes, *options: str) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        get_ffmpeg_exe(), "-nostdin", "-v", "error", "-max_error_rate", "0.02", "-protocol_whitelist", "pipe",
        *options, "pipe:1", stdin=-1, stdout=-1, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        output, _ = await asyncio.wait_for(proc.communicate(data), 10)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode or not output:
        raise ValueError("无法解码，请换用有效的 MP3、WAV、M4A、Ogg 或 WebM。")
    return output


def quiet_spans(samples: array) -> list[tuple[float, float]]:
    """Coarse internal low-energy intervals, never phoneme or word boundaries."""
    width = FRAME // 2
    energy = [sum(x*x for x in samples[i:i+width])
              for i in range(0, len(samples)-width+1, width)]
    if not energy:
        return []
    # About 30 dB below a strong frame. Ignore leading/trailing quiet and brief closures.
    threshold = max(sorted(energy)[len(energy)*9//10] / 1000, width * 16**2)
    gaps, start = [], 0
    for quiet, frames in groupby(energy, key=lambda e: e < threshold):
        end = start + sum(1 for _ in frames)
        if quiet and start and end < len(energy) and end - start >= 7:
            gaps.append((round(start*.03, 2), round(end*.03, 2)))
        start = end
    return gaps


async def prepare(data: bytes) -> tuple[bytes, list[tuple[float, float]]]:
    if not 0 < len(data) <= LIMIT:
        raise ValueError("请上传非空且不超过 10 MB 的音频。")
    source = ("-format_whitelist", "mp3,wav,ogg,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,flac,aac",
              "-i", "pipe:0", "-map", "0:a:0", "-t", "31")
    pcm = await _convert(data, *source, "-ac", "1", "-ar", str(RATE), "-f", "s16le")
    # Allow encoder padding at the 30 second boundary.
    if len(pcm) > RATE * 2 * 30.1:
        raise ValueError("录音超过 30 秒，请拆成更短的句子。")
    samples = array("h", pcm)
    if sum(abs(x) >= 32760 for x in samples) > len(samples) * .04:
        raise ValueError("录音失真，请远离麦克风后重录。")
    vad = webrtcvad.Vad(2)
    speech = sum(vad.is_speech(pcm[i:i + FRAME], RATE)
                 for i in range(0, len(pcm) - FRAME + 1, FRAME))
    if speech < 6 or max(map(abs, samples)) < 250:
        raise ValueError("没有检测到清晰语音，请靠近麦克风重录。")
    if data.startswith(b"ID3") or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        mp3 = await _convert(data, *source, "-map_metadata", "-1", "-c:a", "copy", "-f", "mp3")
    else:
        mp3 = await _convert(pcm, "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
                             "-c:a", "libmp3lame", "-b:a", "64k", "-f", "mp3")
    return mp3, quiet_spans(samples)
