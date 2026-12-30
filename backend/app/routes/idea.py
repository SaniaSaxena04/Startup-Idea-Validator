from io import BytesIO
import inspect
import logging
import re
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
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


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/ideas",
    tags=["Idea Extraction"],
)

report_agent = ReportGenerationAgent()


def _dump_if_model(val: Any) -> Any:
    return val.model_dump() if hasattr(val, "model_dump") else val


def _unwrap_agent_block(val: Any, wrapper_keys: tuple[str, ...]) -> Any:
    val = _dump_if_model(val)
    if isinstance(val, dict):
        for key in wrapper_keys:
            inner = val.get(key)
            if isinstance(inner, (dict, list)) and set(val.keys()).issubset(
                {key, "status", "errors", "limitations"}
            ):
                return _dump_if_model(inner)
    return val


def _normalize_report_payload(payload: ReportGenerationRequest) -> ReportGenerationRequest:
    """Map actual CombinedIdeaExtractResponse-style fields if callers pass them."""
    startup_idea = _dump_if_model(payload.startup_idea)
    startup_dict = startup_idea if isinstance(startup_idea, dict) else {}

    extracted = _dump_if_model(payload.extracted_idea)
    if extracted is None and startup_dict:
        if isinstance(startup_dict.get("idea"), dict):
            extracted = _dump_if_model(startup_dict["idea"])
        elif any(k in startup_dict for k in ("startup_name", "name", "title", "problem", "solution")):
            extracted = startup_dict

    market_research = payload.market_research
    if market_research is None and "market_research" in startup_dict:
        market_research = startup_dict.get("market_research")
    market_research = _unwrap_agent_block(market_research, ("market_research", "data", "result"))

    market_opportunity = payload.market_opportunity
    if market_opportunity is None and "market_opportunity" in startup_dict:
        market_opportunity = startup_dict.get("market_opportunity")
    market_opportunity = _unwrap_agent_block(
        market_opportunity, ("market_opportunity", "data", "result")
    )

    competitor_analysis = payload.competitor_analysis
    if competitor_analysis is None and "competitor_analysis" in startup_dict:
        competitor_analysis = startup_dict.get("competitor_analysis")
    competitor_analysis = _unwrap_agent_block(
        competitor_analysis, ("competitor_analysis", "data", "result")
    )

    mvp_recommendations = payload.mvp_recommendations
    if mvp_recommendations is None and "mvp_recommendations" in startup_dict:
        mvp_recommendations = startup_dict.get("mvp_recommendations")
    mvp_recommendations = _unwrap_agent_block(
        mvp_recommendations, ("mvp_recommendations", "data", "result", "output")
    )

    gtm_strategy = payload.gtm_strategy
    if gtm_strategy is None and "gtm_strategy" in startup_dict:
        gtm_strategy = startup_dict.get("gtm_strategy")
    gtm_strategy = _unwrap_agent_block(
        gtm_strategy, ("gtm_strategy", "data", "result", "output")
    )

    swot = payload.swot_analysis
    if swot is None and startup_dict:
        raw_swot = startup_dict.get("swot_risk_analysis") or startup_dict.get("swot_analysis")
        swot = _dump_if_model(raw_swot)
    swot = _unwrap_agent_block(swot, ("swot_risk_analysis", "swot_analysis", "data", "result"))

    logger.debug(
        "Normalized report payload keys: idea=%s mr=%s mo=%s comp=%s mvp=%s gtm=%s swot=%s",
        list(extracted.keys()) if isinstance(extracted, dict) else type(extracted).__name__,
        list(market_research.keys()) if isinstance(market_research, dict) else type(market_research).__name__,
        list(market_opportunity.keys()) if isinstance(market_opportunity, dict) else type(market_opportunity).__name__,
        list(competitor_analysis.keys()) if isinstance(competitor_analysis, dict) else type(competitor_analysis).__name__,
        list(mvp_recommendations.keys()) if isinstance(mvp_recommendations, dict) else type(mvp_recommendations).__name__,
        list(gtm_strategy.keys()) if isinstance(gtm_strategy, dict) else type(gtm_strategy).__name__,
        list(swot.keys()) if isinstance(swot, dict) else type(swot).__name__,
    )

    return ReportGenerationRequest(
        startup_idea=startup_idea,
        extracted_idea=extracted,
        market_research=market_research,
        market_opportunity=market_opportunity,
        competitor_analysis=competitor_analysis,
        mvp_recommendations=mvp_recommendations,
        gtm_strategy=gtm_strategy,
        swot_analysis=swot,
        advisor_notes=payload.advisor_notes,
    )


def _render_pdf(report: StartupReportResponse, mode: Literal["color", "bw"]) -> bytes:
    params = inspect.signature(build_report_pdf).parameters
    if "mode" in params:
        return build_report_pdf(report, mode=mode)
    if "color_mode" in params:
        return build_report_pdf(report, color_mode=mode)
    return build_report_pdf(report)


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
def download_startup_report_pdf(
    payload: ReportGenerationRequest,
    mode: Literal["color", "bw"] = Query(default="color"),
):
    try:
        normalized = _normalize_report_payload(payload)
        report = report_agent.generate(normalized)
        pdf_bytes = _render_pdf(report, mode=mode)
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", report.startup_name).strip("_") or "startup_report"
        suffix = "_bw" if mode == "bw" else ""
        filename = f"{safe_name}_validation_report{suffix}.pdf"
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