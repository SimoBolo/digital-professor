import asyncio
import ssl

import pytest

import dprof.tts as tts_mod
from dprof.tts import CachedTTS, EdgeTTS, audio_duration_ms, install_windows_ssl, synth_all

from conftest import FakeTTS


def run(coro):
    return asyncio.run(coro)


def test_cache_hit(tmp_path):
    inner = FakeTTS(tmp_path / "fake")
    cached = CachedTTS(inner, tmp_path / "cache")
    a = run(cached.synth("ciao a tutti", "v1", "+0%"))
    b = run(cached.synth("ciao a tutti", "v1", "+0%"))
    assert len(inner.calls) == 1
    assert (cached.hits, cached.misses) == (1, 1)
    assert [w.text for w in b.words] == ["ciao", "a", "tutti"]
    assert b.duration_ms == a.duration_ms == 1100
    assert b.mp3.exists()


def test_cache_key_changes_with_voice_and_rate(tmp_path):
    inner = FakeTTS(tmp_path / "fake")
    cached = CachedTTS(inner, tmp_path / "cache")
    run(cached.synth("ciao", "v1", "+0%"))
    run(cached.synth("ciao", "v2", "+0%"))
    run(cached.synth("ciao", "v1", "+10%"))
    assert len(inner.calls) == 3


def test_atomic_write_on_failure(tmp_path):
    class Boom:
        async def synth(self, text, voice, rate):
            raise ConnectionError("rete assente")

    cache_dir = tmp_path / "cache"
    cached = CachedTTS(Boom(), cache_dir)
    with pytest.raises(ConnectionError):
        run(cached.synth("ciao", "v", "+0%"))
    assert list(cache_dir.glob("*")) == []
    good = CachedTTS(FakeTTS(tmp_path / "fake"), cache_dir)
    run(good.synth("ciao", "v", "+0%"))
    assert sorted(p.suffix for p in cache_dir.glob("*")) == [".json", ".mp3"]


def test_retry_then_success(tmp_path, monkeypatch):
    slept = []

    async def fake_sleep(s):
        slept.append(s)

    monkeypatch.setattr(tts_mod, "_sleep", fake_sleep)
    inner = FakeTTS(tmp_path / "fake")
    real = inner.synth
    fails = {"n": 0}

    async def flaky(text, voice, rate):
        if fails["n"] < 2:
            fails["n"] += 1
            raise ConnectionError("x")
        return await real(text, voice, rate)

    inner.synth = flaky
    out = run(synth_all(inner, [("uno due", "v", "+0%")]))
    assert out[0].duration_ms == 800
    assert slept == [1, 2]


def test_synth_all_keeps_order_and_gives_up(tmp_path, monkeypatch):
    async def no_sleep(s):
        pass

    monkeypatch.setattr(tts_mod, "_sleep", no_sleep)
    inner = FakeTTS(tmp_path / "fake")
    out = run(synth_all(inner, [("a", "v", "+0%"), ("a b c", "v", "+0%"), ("a b", "v", "+0%")], concurrency=2))
    assert [s.duration_ms for s in out] == [500, 1100, 800]

    class Boom:
        async def synth(self, text, voice, rate):
            raise ConnectionError("giù")

    with pytest.raises(ConnectionError):
        run(synth_all(Boom(), [("a", "v", "+0%")]))


def test_audio_duration_ms(tmp_path):
    inner = FakeTTS(tmp_path / "fake")
    s = run(inner.synth("uno due tre", "v", "+0%"))
    assert abs(audio_duration_ms(s.mp3) - s.duration_ms) < 80


def test_ssl_patch():
    install_windows_ssl()
    import edge_tts.communicate as c
    import edge_tts.network as n
    import edge_tts.voices as v

    for m in (n, c, v):
        assert m.SSL_CTX.verify_mode == ssl.CERT_REQUIRED
    assert n.SSL_CTX is c.SSL_CTX is v.SSL_CTX


@pytest.mark.live
def test_edge_live(tmp_path):
    s = run(EdgeTTS(tmp_path).synth("Ciao a tutti, questa è una prova.", "it-IT-IsabellaNeural", "+0%"))
    assert len(s.words) >= 3
    assert s.duration_ms > 0
    assert s.words[0].start_ms >= 0 and s.words[-1].end_ms <= s.duration_ms + 200
