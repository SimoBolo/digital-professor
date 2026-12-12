"""Stima della durata prima di sintetizzare la voce (±10%): parole pronunciate + pause + previsioni."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .blocks import expand_auto_narration
from .model import Lesson, Predict, Sentence
from .speech import speak
from .timeline import TimingParams

SEC_PER_WORD = 0.44  # voce Isabella a velocità normale; tarato su due lezioni reali (errore < 5%)


@dataclass
class SceneEstimate:
    title: str
    words: int
    seconds: float


@dataclass
class Estimate:
    scenes: list[SceneEstimate] = field(default_factory=list)

    @property
    def words(self) -> int:
        return sum(s.words for s in self.scenes)

    @property
    def total_s(self) -> float:
        return sum(s.seconds for s in self.scenes)


def fmt_ms(ms: float) -> str:
    m, s = divmod(round(ms / 1000), 60)
    return f"{m}:{s:02d}"


def rate_factor(rate: str) -> float:
    m = re.fullmatch(r"([+-]?\d+)%", rate.strip())
    return 1 + int(m.group(1)) / 100 if m else 1.0


def estimate(lesson: Lesson) -> Estimate:
    lesson = expand_auto_narration(lesson)
    tp = TimingParams()
    per_word = SEC_PER_WORD / max(rate_factor(lesson.rate), 0.3)
    out = Estimate()
    for sc in lesson.scenes:
        words, secs = 0, 0.0
        for it in sc.items:
            if isinstance(it, Predict):
                n = len(speak(it.question).words)
                secs += n * per_word + (tp.predict_ms + tp.answer_ms) / 1000
                words += n
            elif isinstance(it, Sentence):
                n = len(speak(it.parts).words)
                words += n
                secs += n * per_word + tp.sentence_gap_ms / 1000 + (tp.paragraph_gap_ms / 1000 if it.para_end else 0)
        out.scenes.append(SceneEstimate(sc.title or sc.id, words, secs))
    return out
