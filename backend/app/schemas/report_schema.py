from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ReportSection(BaseModel):
    number: int
    title: str
    content: str
    bullets: List[str] = Field(default_factory=list)
    table_headers: List[str] = Field(default_factory=list)
    table_rows: List[List[str]] = Field(default_factory=list)
    status: str = "available"  # "available" | "partial" | "unavailable"


class StartupReportResponse(BaseModel):
    startup_name: str
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )
    executive_summary: str
    sections: List[ReportSection]
    limitations: List[str] = Field(default_factory=list)
    missing_agents: List[str] = Field(default_factory=list)


class ReportGenerationRequest(BaseModel):
    startup_idea: Dict[str, Any] = Field(default_factory=dict)
    extracted_idea: Optional[Dict[str, Any]] = None
    market_research: Optional[Dict[str, Any]] = None
    market_opportunity: Optional[Dict[str, Any]] = None
    competitor_analysis: Optional[Dict[str, Any]] = None
    mvp_recommendations: Optional[Dict[str, Any]] = None
    gtm_strategy: Optional[Dict[str, Any]] = None
    swot_analysis: Optional[Dict[str, Any]] = None
    advisor_notes: Optional[List[Dict[str, Any]]] = None