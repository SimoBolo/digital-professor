import subprocess
import uuid
from pathlib import Path

from dprof.tts import Synth, WordTime


def make_silent_mp3(path: Path, ms: int) -> Path:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
         "-t", str(ms / 1000), "-c:a", "libmp3lame", "-b:a", "48k", str(path)],
        check=True)
    return path


class FakeTTS:
    """Voce finta: 300 ms per parola, prima parola a 100 ms, mp3 silenzioso reale."""

    def __init__(self, out_dir: Path):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.calls: list[tuple[str, str, str]] = []

    async def synth(self, text: str, voice: str, rate: str) -> Synth:
        self.calls.append((text, voice, rate))
        words = text.split()
        times = [WordTime(w, 100 + 300 * i, 100 + 300 * i + 280) for i, w in enumerate(words)]
        duration = 300 * len(words) + 200
        mp3 = make_silent_mp3(self.out_dir / f"{uuid.uuid4().hex}.mp3", duration)
        return Synth(mp3, times, duration)
