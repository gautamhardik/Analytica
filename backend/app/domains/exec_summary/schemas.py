from typing import Literal

from pydantic import BaseModel

from app.shared.schemas import Scope

Sentiment = Literal["positive", "neutral", "warning"]


class ReportSection(BaseModel):
    title: str
    summary: str
    sentiment: Sentiment
    metrics: list[str]
    recommendation: str
    platform_wide: bool = False


class ExecutiveReport(BaseModel):
    scope: Scope
    generated_at: str
    executive_summary: str
    sections: list[ReportSection]
    key_risks: list[str]
    opportunities: list[str]
    overall_sentiment: Sentiment
