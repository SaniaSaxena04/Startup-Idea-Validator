from io import BytesIO
import re
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.advisor_agent import run_conversational_advisor
from app.agents.competitor_agent import analyze_competitors
from app.agents.gtm_strategy_agent import gtm_strategy_agent
from app.agents.market_research_agent import run_market_research
from app.agents.mvp_feature_agent import recommend_mvp_features
from app.agents.report_generation_agent import ReportGenerationAgent
from app.agents.swot_risk_agent import analyze_swot_risks
from app.schemas.idea_schema import (
    AdvisorChatRequest,
    AdvisorChatResponse,
    CombinedIdeaExtractResponse,
    IdeaExtractRequest,
)
from app.schemas.report_schema import (
    ReportGenerationRequest,
    StartupReportResponse,
)
from app.schemas.swot_schema import AgentError, SwotRiskAnalysis
from app.services.llm_service import (
    LLMServiceError,
    gemini_extractor,
)
from app.services.pdf_service import build_report_pdf


router = APIRouter(
    prefix="/api/ideas",
    tags=["Idea Extraction"],
)

report_agent = ReportGenerationAgent()


def _normalize_report_payload(payload: ReportGenerationRequest) -> ReportGenerationRequest:
    """Map actual CombinedIdeaExtractResponse-style fields if callers pass them."""
    extracted = payload.extracted_idea
    if extracted is None and isinstance(payload.startup_idea, dict):
        if "idea" in payload.startup_idea and isinstance(payload.startup_idea["idea"], dict):
            extracted = payload.startup_idea["idea"]

    swot = payload.swot_analysis
    if swot is None and isinstance(payload.startup_idea, dict):
        raw_swot = payload.startup_idea.get("swot_risk_analysis")
        if hasattr(raw_swot, "model_dump"):
            swot = raw_swot.model_dump()
        elif isinstance(raw_swot, dict):
            swot = raw_swot

    def _dump_if_model(val: Any) -> Any:
        return val.model_dump() if hasattr(val, "model_dump") else val

    return ReportGenerationRequest(
        startup_idea=payload.startup_idea,
        extracted_idea=_dump_if_model(extracted),
        market_research=_dump_if_model(payload.market_research),
        market_opportunity=_dump_if_model(payload.market_opportunity),
        competitor_analysis=_dump_if_model(payload.competitor_analysis),
        mvp_recommendations=_dump_if_model(payload.mvp_recommendations),
        gtm_strategy=_dump_if_model(payload.gtm_strategy),
        swot_analysis=_dump_if_model(swot),
        advisor_notes=payload.advisor_notes,
    )


@router.post(
    "/extract",
    response_model=CombinedIdeaExtractResponse,
    summary="Extract startup idea and run market research, opportunity, competitor, MVP feature, GTM strategy, and SWOT/risk analysis",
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

    # Determine geographic scope.

    if payload.geographic_scope:
        extracted_idea.geographic_scope = payload.geographic_scope

    scope = (
        extracted_idea.geographic_scope or "Global"
    )

    # =============================================
    # STEP 2: Market Research + Market Opportunity
    # Karen's expanded agent
    # =============================================

    market_research = None
    market_opportunity = None
    research_output = None

    research_error = None
    market_opportunity_error = None

    try:

        research_output = run_market_research(
            idea=extracted_idea,
            geographic_scope=scope,
        )

        # Extract Gemini market opportunity analysis.

        market_opportunity = research_output.get(
            "market_opportunity"
        )

        market_opportunity_error = research_output.get(
            "market_analysis_error"
        )

        # Keep only fields defined in MarketResearchResponse.

        market_research = {
            "searched_at": research_output["searched_at"],
            "query_generation_method": research_output[
                "query_generation_method"
            ],
            "search_queries": research_output["search_queries"],
            "research": research_output["research"],
            "sources": research_output["sources"],
            "errors": research_output["errors"],
            "note": research_output["note"],
        }

    except Exception:

        research_error = "Market research could not be completed. Check server configuration, API keys, and logs."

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

        if competitor_analysis.get("status") in (
            "error",
            "partial",
            "no_results",
        ):

            competitor_error = (
                "Competitor analysis is incomplete; "
                "review its errors and limitations."
                if competitor_analysis["status"] != "no_results"
                else
                "No supported competitors were found in "
                "the available search evidence."
            )

    except Exception:

        competitor_error = "Competitor analysis could not be completed. Check server configuration, API keys, and logs."

    # =============================================
    # STEP 4: MVP Feature Recommendation Agent
    # =============================================

    mvp_recommendations = None
    mvp_error = None

    try:

        mvp_context = research_output if research_output is not None else market_opportunity

        mvp_recommendations = recommend_mvp_features(
            extracted_idea=extracted_idea,
            market_context=mvp_context,
            competitor_analysis=competitor_analysis,
        )

        if mvp_recommendations.get("status") == "error":

            errors_list = mvp_recommendations.get("errors") or []
            mvp_error = (
                errors_list[0].get("message")
                if errors_list and isinstance(errors_list[0], dict)
                else "MVP feature recommendations could not be generated."
            )

    except Exception:

        mvp_error = "MVP feature recommendations could not be completed. Check server configuration, API keys, and logs."

    # =============================================
    # STEP 5: Karen's GTM Strategy Agent
    # =============================================

    gtm_strategy = None
    gtm_error = None

    try:

        gtm_output = gtm_strategy_agent.run_gtm_research(
            idea=extracted_idea,
            geographic_scope=scope,
            market_opportunity=market_opportunity,
            competitor_analysis=competitor_analysis,
        )

        gtm_strategy = gtm_output.get("gtm_strategy")
        gtm_error = gtm_output.get("gtm_analysis_error")

        if not gtm_error and gtm_output.get("errors"):
            details = "; ".join(
                f"{err.get('category', 'error')}: {err.get('message')}"
                for err in gtm_output["errors"]
                if isinstance(err, dict) and err.get("message")
            )
            gtm_error = (
                f"GTM strategy generation is incomplete ({details})."
                if details
                else "GTM strategy generation is incomplete; review its errors and limitations."
            )

    except Exception:

        gtm_error = "GTM strategy generation could not be completed. Check server configuration, API keys, and logs."

    # =============================================
    # STEP 6: Monika's SWOT & Risk Analysis Agent
    # =============================================

    try:
        swot_risk_analysis = analyze_swot_risks(
            extracted_idea, research_output, competitor_analysis
        )
    except Exception:
        swot_risk_analysis = SwotRiskAnalysis(
            status="error",
            errors=[AgentError(stage="swot_analysis", message="SWOT analysis could not be completed.")],
        )

    # =============================================
    # STEP 7: Return combined response
    # =============================================

    return CombinedIdeaExtractResponse(
        swot_risk_analysis=swot_risk_analysis,
        idea=extracted_idea,
        market_research=market_research,
        research_error=research_error,
        market_opportunity=market_opportunity,
        market_opportunity_error=market_opportunity_error,
        competitor_analysis=competitor_analysis,
        competitor_error=competitor_error,
        mvp_recommendations=mvp_recommendations,
        mvp_error=mvp_error,
        gtm_strategy=gtm_strategy,
        gtm_error=gtm_error,
    )


@router.post(
    "/advise",
    response_model=AdvisorChatResponse,
    summary="Ask follow-up strategic questions grounded in the startup analysis",
)
def advise_on_startup_idea(payload: AdvisorChatRequest):
    result = run_conversational_advisor(
        message=payload.message,
        context=payload.context,
        history=[turn.model_dump() for turn in payload.history],
    )
    return AdvisorChatResponse(**result)


@router.post(
    "/report/generate",
    response_model=StartupReportResponse,
    summary="Consolidate all agent outputs into a structured startup validation report",
)
def generate_startup_report(payload: ReportGenerationRequest):
    try:
        normalized = _normalize_report_payload(payload)
        return report_agent.generate(normalized)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate startup report: {str(exc)}",
        ) from exc


@router.post(
    "/report/download",
    summary="Generate and download the startup validation report as a PDF",
)
def download_startup_report_pdf(payload: ReportGenerationRequest):
    try:
        normalized = _normalize_report_payload(payload)
        report = report_agent.generate(normalized)
        pdf_bytes = build_report_pdf(report)
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", report.startup_name).strip("_") or "startup_report"
        filename = f"{safe_name}_validation_report.pdf"
        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "private, no-store",
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate downloadable PDF: {str(exc)}",
        ) from exc