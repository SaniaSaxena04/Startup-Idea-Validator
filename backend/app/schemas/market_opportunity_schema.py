
from pydantic import BaseModel, Field
from typing import Optional


class MarketEstimate(BaseModel):
    value: Optional[str] = None
    year: Optional[str] = None
    geography: Optional[str] = None
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    source_excerpt: Optional[str] = None
    notes: Optional[str] = None


class MarketSize(BaseModel):
    tam: Optional[MarketEstimate] = None
    sam: Optional[MarketEstimate] = None
    som: Optional[MarketEstimate] = None
    growth_rate: Optional[MarketEstimate] = None


class MarketTrend(BaseModel):
    trend: str
    description: str
    evidence: Optional[str] = None
    source_urls: list[str] = Field(default_factory=list)


class CustomerSegment(BaseModel):
    name: str
    description: str
    needs: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)
    evidence: Optional[str] = None
    source_urls: list[str] = Field(default_factory=list)


class MarketOpportunityResponse(BaseModel):
    industry: str
    geographic_scope: str

    market_size: MarketSize = Field(default_factory=MarketSize)

    trends: list[MarketTrend] = Field(default_factory=list)

    customer_segments: list[CustomerSegment] = Field(
        default_factory=list
    )

    primary_target_segments: list[str] = Field(
        default_factory=list
    )

    secondary_target_segments: list[str] = Field(
        default_factory=list
    )

    sources: list[str] = Field(default_factory=list)

    limitations: list[str] = Field(default_factory=list)
