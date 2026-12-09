"""Typed data passed between agents."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class GatherOutput(BaseModel):
    counts: dict  # nested dict of count-endpoint results, keyed by table name
    sample_files: dict[str, list[str]]  # drug -> cache sha256 list of record pages
    data_date: str | None
    api_live: int
    api_cache: int


class ProcessOutput(BaseModel):
    tables_dir: str
    tables: dict[str, list[dict]]  # table name -> rows
    missing_fields: list[dict]
    sample_quality: list[dict]


class Finding(BaseModel):
    id: str
    title: str
    claim: str
    value: float
    unit: str
    parts: dict[str, float]  # named numbers behind the claim (shares in %)
    evidence: dict  # table name + rows + query description
    summary: str
    next_step: str
    status: Literal["PENDING", "CONFIRMED", "ADJUSTED", "REJECTED"] = "PENDING"
    validation: dict = Field(default_factory=dict)
    summary_source: str = "template"


class AnalyzeOutput(BaseModel):
    findings: list[Finding]
    headline: str


class ValidateOutput(BaseModel):
    findings: list[Finding]
    limits: list[str]
