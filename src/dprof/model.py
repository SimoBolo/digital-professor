"""Strutture dati condivise dello script di lezione."""
from __future__ import annotations

from dataclasses import dataclass, field


class ScriptError(Exception):
    def __init__(self, msg: str, line: int = 0):
        super().__init__(f"riga {line}: {msg}" if line else msg)
        self.msg = msg
        self.line = line


@dataclass
class Text:
    s: str


@dataclass
class Math:
    latex: str
    spoken: str | None = None


@dataclass
class RefTok:
    name: str
    sub: str | None = None
    target: str | None = None
    hide: bool = False
    line: int = 0


Part = Text | Math | RefTok


@dataclass
class Sentence:
    parts: list[Part]
    scene: str
    line: int
    para_end: bool = False
    auto: bool = False


@dataclass
class Predict:
    question: list[Part]
    answer: str
    line: int


@dataclass
class Obj:
    name: str
    kind: str
    args: str
    body: list[str]
    line: int
    label: str = ""


@dataclass
class Scene:
    id: str
    title: str
    objects: list[Obj] = field(default_factory=list)
    items: list[Sentence | Predict] = field(default_factory=list)


@dataclass
class Lesson:
    title: str = ""
    lang: str = "it"
    voice: str = "it-IT-IsabellaNeural"
    predict: bool = True
    rate: str = "+0%"
    target_min: float | None = None
    scenes: list[Scene] = field(default_factory=list)
