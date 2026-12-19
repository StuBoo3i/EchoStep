import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


def words(sentence: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9]+(?:['’\-][a-zA-Z0-9]+)*", sentence)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Blind(Strict):
    transcript: str = Field(max_length=800)
    hearing: Text
    transitions: Text
    prosody: Text


class Point(Strict):
    wordIndex: int = Field(ge=0)
    word: Text
    ipa: str = Field(max_length=80)
    category: Literal["focus", "review", "unclear"]
    observation: Text
    suggestion: Text
    practice: Text


class Phrase(Strict):
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    phrase: Text
    skill: Literal["linking", "weak_form", "consonants", "stress", "phrasing", "intonation"]
    status: Literal["natural", "practice", "review", "unclear"]
    observation: Text
    suggestion: Text
    practice: Text


class Report(Strict):
    quality: Literal["clear", "unclear"]
    summary: Text
    feedback: list[Point] = Field(max_length=3)
    flow: list[Phrase] = Field(default_factory=list, max_length=3)

    def check(self, tokens: list[str]):
        seen = set()
        for p in self.feedback:
            if (p.wordIndex >= len(tokens) or tokens[p.wordIndex] != p.word
                    or p.wordIndex in seen or self.quality == "unclear"):
                raise ValueError("评测反馈与原文位置不匹配，请重试。")
            seen.add(p.wordIndex)
        spans = set()
        for p in self.flow:
            key = (p.start, p.end, p.skill)
            if (self.quality == "unclear" or not 0 <= p.start < p.end < len(tokens)
                    or words(p.phrase) != tokens[p.start:p.end + 1] or key in spans):
                raise ValueError("语流反馈与原文词组不匹配，请检查词序。")
            spans.add(key)
        return self


class SpokenReport(Report):
    # Old imports may lack flow. New listening passes must explicitly report it.
    flow: list[Phrase] = Field(max_length=3)

    def check(self, tokens: list[str]):
        if self.quality == "clear" and len(tokens) > 1 and not self.flow:
            raise ValueError("未收到词组语流分析，请重试。")
        return super().check(tokens)
