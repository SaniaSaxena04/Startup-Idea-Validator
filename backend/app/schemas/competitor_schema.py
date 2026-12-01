"""Validated analysis output; startup input remains IdeaExtractResponse."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class EvidenceClaim(BaseModel):
    text: str
    source_url: str = Field(..., description="Exact URL from the supplied search results")
    quote: str = Field(..., description="Short verbatim excerpt from that result's content")


class CompetitorFinding(BaseModel):
    name: str
    category: Literal["direct", "indirect"]
    website: Optional[str] = Field(..., description="Official website if retrieved, else null")
    summary: EvidenceClaim
    relevance: str
    key_features: List[EvidenceClaim]
    strengths: List[EvidenceClaim]
    weaknesses: List[EvidenceClaim]


class OpportunityHypothesis(BaseModel):
    text: str
    source_urls: List[str]


class CompetitorAnalysisOutput(BaseModel):
    competitors: List[CompetitorFinding]
    market_gaps: List[OpportunityHypothesis]
    differentiation_suggestions: List[OpportunityHypothesis]
    limitations: List[str]
