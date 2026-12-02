from fastapi import APIRouter, HTTPException

from app.agents.competitor_agent import analyze_competitors
from app.agents.market_opportunity_agent import run_market_opportunity_analysis
from app.agents.market_research_agent import run_market_research
from app.schemas.idea_schema import (
    CombinedIdeaExtractResponse,
    IdeaExtractRequest,
)
from app.services.llm_service import (
    LLMServiceError,
    gemini_extractor,
)

router = APIRouter(
    prefix="/api/ideas",
    tags=["Idea Extraction"],
)


@router.post(
    "/extract",
    response_model=CombinedIdeaExtractResponse,
    summary="Extract startup idea and run sequential market opportunity, competitor, and market research agents",
)
def extract_startup_idea(payload: IdeaExtractRequest):
    # =============================================
    # STEP 1: Extract startup idea using Gemini
    # =============================================
    try:
        extracted_idea = gemini_extractor.extract_idea(payload)
    except LLMServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc

    if payload.geographic_scope and extracted_idea.geographic_scope == "Global":
        extracted_idea.geographic_scope = payload.geographic_scope

    scope = payload.geographic_scope or extracted_idea.geographic_scope or "Global"

    # =============================================
    # STEP 2: Karen's Market Opportunity & Segmentation Agent
    # =============================================
    market_opportunity = None
    market_opportunity_error = None
    try:
        market_opportunity = run_market_opportunity_analysis(
            idea=extracted_idea,
            geographic_scope=scope,
        )
    except Exception as exc:
        market_opportunity_error = str(exc)

    # =============================================
    # STEP 3: Monika's Competitor Discovery Agent
    # =============================================
    competitor_analysis = None
    competitor_error = None
    try:
        competitor_analysis = analyze_competitors(
            extracted_idea=extracted_idea,
            market_context=market_opportunity,
        )
        if competitor_analysis.get("status") in ("error", "partial", "no_results"):
            competitor_error = (
                "Competitor analysis is incomplete; review its errors and limitations."
                if competitor_analysis["status"] != "no_results"
                else "No supported competitors were found in the available search evidence."
            )
    except Exception as exc:
        competitor_error = str(exc)

    # =============================================
    # STEP 4: Milestone 1 Market Research (Tavily + Gemini)
    # =============================================
    market_research = None
    research_error = None
    try:
        market_research = run_market_research(extracted_idea)
    except Exception as exc:
        research_error = str(exc)

    return CombinedIdeaExtractResponse(
        idea=extracted_idea,
        market_research=market_research,
        research_error=research_error,
        market_opportunity=market_opportunity,
        market_opportunity_error=market_opportunity_error,
        competitor_analysis=competitor_analysis,
        competitor_error=competitor_error,
    )
