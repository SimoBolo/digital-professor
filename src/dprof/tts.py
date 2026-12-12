"""Sintesi vocale: interfaccia, Edge TTS, cache atomica, SSL con archivio Windows."""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import ssl
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_sleep = asyncio.sleep  # sostituibile nei test


@dataclass
class WordTime:
    text: str
    start_ms: int
    end_ms: int


@dataclass
class Synth:
    mp3: Path
    words: list[WordTime]
    duration_ms: int


class TTS(Protocol):
    async def synth(self, text: str, voice: str, rate: str) -> Synth: ...


def audio_duration_ms(path: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True).stdout.strip()
    return round(float(out) * 1000)


def install_windows_ssl() -> None:
    """Usa l'archivio certificati di sistema (con la verifica attiva).

    Serve quando un antivirus (es. Avast) intercetta l'HTTPS con una propria radice,
    che `certifi` non conosce. Il nome SSL_CTX e' importato in ogni modulo di edge_tts.
    """
    import edge_tts.communicate
    import edge_tts.network
    import edge_tts.voices

    ctx = ssl.create_default_context()
    for mod in (edge_tts.network, edge_tts.communicate, edge_tts.voices):
        mod.SSL_CTX = ctx


class EdgeTTS:
    def __init__(self, out_dir: Path):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    async def synth(self, text: str, voice: str, rate: str) -> Synth:
        import edge_tts

        install_windows_ssl()
        com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
        audio = bytearray()
        words: list[WordTime] = []
        async for ch in com.stream():
            if ch["type"] == "audio":
                audio += ch["data"]
            elif ch["type"] == "WordBoundary":
                start = ch["offset"] // 10_000
                words.append(WordTime(ch["text"], start, start + ch["duration"] // 10_000))
        if not audio:
            raise RuntimeError(f"Edge TTS non ha restituito audio per: {text[:40]!r}")
        path = self.out_dir / f"{uuid.uuid4().hex}.mp3"
        path.write_bytes(bytes(audio))
        return Synth(path, words, await asyncio.to_thread(audio_duration_ms, path))


class CachedTTS:
    def __init__(self, inner: TTS, cache_dir: Path):
        self.inner = inner
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key(text: str, voice: str, rate: str) -> str:
        return hashlib.sha1(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()

    async def synth(self, text: str, voice: str, rate: str) -> Synth:
        k = self.key(text, voice, rate)
        mp3, meta = self.cache_dir / f"{k}.mp3", self.cache_dir / f"{k}.json"
        if mp3.exists() and meta.exists():
            self.hits += 1
            data = json.loads(meta.read_text(encoding="utf-8"))
            return Synth(mp3, [WordTime(**w) for w in data["words"]], data["duration_ms"])
        self.misses += 1
        res = await self.inner.synth(text, voice, rate)
        tmp_mp3, tmp_meta = mp3.with_suffix(".mp3.tmp"), meta.with_suffix(".json.tmp")
        try:
            shutil.copyfile(res.mp3, tmp_mp3)
            tmp_meta.write_text(json.dumps(
                {"words": [w.__dict__ for w in res.words], "duration_ms": res.duration_ms},
                ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_mp3, mp3)
            os.replace(tmp_meta, meta)  # il json per ultimo: la sua presenza = voce valida
        except BaseException:
            tmp_mp3.unlink(missing_ok=True)
            tmp_meta.unlink(missing_ok=True)
            raise
        return Synth(mp3, res.words, res.duration_ms)


async def synth_all(tts: TTS, jobs: list[tuple[str, str, str]], concurrency: int = 4) -> list[Synth]:
    sem = asyncio.Semaphore(concurrency)

    async def one(job: tuple[str, str, str]) -> Synth:
        async with sem:
            for attempt in range(3):
                try:
                    return await tts.synth(*job)
                except Exception:
                    if attempt == 2:
                        raise
                    await _sleep(attempt + 1)
        raise AssertionError("unreachable")

    return list(await asyncio.gather(*(one(j) for j in jobs)))
