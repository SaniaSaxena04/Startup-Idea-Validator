import os
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.schemas.report_schema import (
    ReportGenerationRequest,
    ReportSection,
    StartupReportResponse,
)

logger = logging.getLogger(__name__)


def _has_data(obj: Any) -> bool:
    if obj is None:
        return False
    if isinstance(obj, (dict, list, str)):
        return len(obj) > 0
    return True


def _as_text(value: Any, fallback: str = "Not available from upstream agent.") -> str:
    if value is None:
        return fallback
    if isinstance(value, str):
        return value.strip() or fallback
    if isinstance(value, list):
        items = [str(item).strip() for item in value if str(item).strip()]
        return "; ".join(items) if items else fallback
    if isinstance(value, dict):
        return json.dumps(value, indent=2, ensure_ascii=False)
    return str(value)


def _as_bullets(value: Any) -> List[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [
            item.get("name") or item.get("title") or item.get("feature") or json.dumps(item)
            if isinstance(item, dict)
            else str(item).strip()
            for item in value
            if item
        ]
    if isinstance(value, str):
        return [line.strip("- •").strip() for line in value.splitlines() if line.strip()]
    return []


class ReportGenerationAgent:
    """Consolidates all multi-agent outputs into a structured 12-section Startup Validation Report."""

    def __init__(self) -> None:
        self.model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.fallback_model = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

    def _synthesize_with_gemini(self, context_summary: str) -> Optional[Dict[str, str]]:
        """Optional Gemini polish for Executive Summary & Final Recommendations."""
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None

        prompt = (
            "You are a senior startup analyst. Using ONLY the provided validated agent findings, "
            "write:\n"
            "1) A concise Executive Summary (4-6 sentences).\n"
            "2) Final Recommendations and Conclusion (3-5 actionable sentences).\n"
            "DO NOT invent statistics, competitors, or findings that are not in the input. "
            "If some agents are missing, acknowledge them briefly.\n"
            'Return STRICT JSON with keys "executive_summary" and "conclusion".\n\n'
            f"FINDINGS:\n{context_summary[:12000]}"
        )

        try:
            from google import genai  # uses google-genai SDK if installed

            client = genai.Client(api_key=api_key)
            for candidate in [self.model_name, self.fallback_model]:
                try:
                    resp = client.models.generate_content(
                        model=candidate,
                        contents=prompt,
                    )
                    raw = (resp.text or "").strip()
                    if raw.startswith("```"):
                        raw = raw.strip("`").replace("json\n", "", 1).strip()
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict) and parsed.get("executive_summary"):
                        return {
                            "executive_summary": str(parsed.get("executive_summary", "")).strip(),
                            "conclusion": str(parsed.get("conclusion", "")).strip(),
                        }
                except Exception as exc:
                    logger.warning("Report synthesis failed on %s: %s", candidate, exc)
        except Exception as exc:
            logger.warning("Gemini client unavailable for report synthesis: %s", exc)
        return None

    def generate(self, payload: ReportGenerationRequest) -> StartupReportResponse:
        idea = payload.extracted_idea or payload.startup_idea or {}
        startup_name = (
            idea.get("startup_name")
            or idea.get("name")
            or idea.get("title")
            or "Startup Idea Validation Report"
        )

        missing_agents: List[str] = []
        limitations: List[str] = []

        if not _has_data(payload.extracted_idea):
            missing_agents.append("Idea Extraction Agent")
        if not _has_data(payload.market_research):
            missing_agents.append("Market Research Agent")
        if not _has_data(payload.market_opportunity):
            missing_agents.append("Market Opportunity Agent")
        if not _has_data(payload.competitor_analysis):
            missing_agents.append("Competitor Analysis Agent")
        if not _has_data(payload.mvp_recommendations):
            missing_agents.append("MVP Feature Recommendation Agent")
        if not _has_data(payload.gtm_strategy):
            missing_agents.append("Go-To-Market Strategy Agent")
        if not _has_data(payload.swot_analysis):
            missing_agents.append("SWOT & Risk Analysis Agent")

        if missing_agents:
            limitations.append(
                f"The following agent outputs were unavailable or incomplete during report generation: "
                f"{', '.join(missing_agents)}."
            )

        mr = payload.market_research or {}
        mo = payload.market_opportunity or {}
        comp = payload.competitor_analysis or {}
        mvp = payload.mvp_recommendations or {}
        gtm = payload.gtm_strategy or {}
        swot = payload.swot_analysis or {}

        # Extract any upstream limitations reported by individual agents
        for label, block in [
            ("Market Research", mr),
            ("Competitor Analysis", comp),
            ("GTM Strategy", gtm),
            ("SWOT & Risk", swot),
        ]:
            if isinstance(block, dict):
                for err in block.get("errors") or block.get("limitations") or []:
                    limitations.append(f"{label}: {err}")

        # Build Competitors Table
        competitor_rows: List[List[str]] = []
        raw_competitors = comp.get("competitors") if isinstance(comp, dict) else []
        if isinstance(raw_competitors, list):
            for c in raw_competitors[:12]:
                if isinstance(c, dict):
                    competitor_rows.append(
                        [
                            str(c.get("name", "N/A")),
                            str(c.get("description") or c.get("summary") or "N/A")[:220],
                            str(c.get("strengths") or c.get("differentiator") or "N/A")[:180],
                        ]
                    )

        # Build SWOT Table
        swot_rows: List[List[str]] = []
        if isinstance(swot, dict):
            for category in ("strengths", "weaknesses", "opportunities", "threats"):
                vals = _as_bullets(swot.get(category))
                swot_rows.append(
                    [category.title(), "; ".join(vals[:6]) if vals else "Not available"]
                )

        # Deterministic fallback summary & conclusion
        default_exec = (
            f"This report consolidates the multi-agent validation findings for {startup_name}. "
            f"It evaluates market opportunity, competitive landscape, target customer segments, "
            f"MVP priorities, go-to-market strategy, SWOT factors, and key execution risks."
        )
        default_conclusion = (
            "Proceed with validating core user assumptions using the prioritized MVP scope, "
            "monitor the identified risks and competitor responses, and re-run any missing "
            "research agents before committing full engineering resources."
        )

        # Optional Gemini refinement
        context_for_llm = json.dumps(
            {
                "startup_name": startup_name,
                "idea": idea,
                "market_opportunity": mo,
                "competitors_count": len(competitor_rows),
                "mvp_summary": mvp,
                "gtm_positioning": gtm.get("market_positioning") if isinstance(gtm, dict) else None,
                "swot_available": _has_data(swot),
                "missing_agents": missing_agents,
            },
            ensure_ascii=False,
        )
        ai_synth = self._synthesize_with_gemini(context_for_llm)
        exec_summary = (ai_synth or {}).get("executive_summary") or default_exec
        conclusion = (ai_synth or {}).get("conclusion") or default_conclusion

        overview_raw = (
            idea.get("summary")
            or idea.get("description")
            or idea.get("idea_text")
            or idea.get("solution")
            or ""
        )
        overview_text = str(overview_raw).strip() if overview_raw else ""

        region_value = (
            idea.get("region")
            or idea.get("geographic_scope")
            or idea.get("location")
            or "Not specified"
        )

        overview_bullets = [
            f"Industry: {idea.get('industry', 'Not specified')}",
            f"Region: {region_value}",
            f"Business Model: {idea.get('business_model', 'Not specified')}",
        ]
        if idea.get("target_audience"):
            overview_bullets.append(f"Target Audience: {idea.get('target_audience')}")

        sections: List[ReportSection] = [
            ReportSection(
                number=1,
                title="Executive Summary",
                content=exec_summary,
                status="available",
            ),
            ReportSection(
                number=2,
                title="Startup Idea Overview",
                content=overview_text,
                bullets=overview_bullets,
                status="available" if _has_data(idea) else "unavailable",
            ),
            ReportSection(
                number=3,
                title="Problem Statement and Proposed Solution",
                content=(
                    f"Problem: {_as_text(idea.get('problem') or idea.get('problem_statement'))}\n\n"
                    f"Proposed Solution: {_as_text(idea.get('solution') or idea.get('proposed_solution'))}"
                ),
                status="available" if _has_data(idea) else "unavailable",
            ),
            ReportSection(
                number=4,
                title="Market Research and Opportunity Analysis",
                content=_as_text(
                    mo.get("summary") or mo.get("opportunity_summary") or mr.get("summary"),
                    "Market research or opportunity data was not available for this run.",
                ),
                bullets=_as_bullets(mo.get("key_insights") or mr.get("insights") or []),
                status="available" if (_has_data(mr) or _has_data(mo)) else "unavailable",
            ),
            ReportSection(
                number=5,
                title="Target Customers and Buyer Segments",
                content=_as_text(
                    mo.get("target_market")
                    or idea.get("target_audience")
                    or (gtm.get("market_positioning") or {}).get("target_market")
                    if isinstance(gtm.get("market_positioning"), dict)
                    else None,
                    "Target customer segments not yet generated.",
                ),
                bullets=_as_bullets(mo.get("customer_segments") or mo.get("segments") or []),
                status="available" if (_has_data(mo) or _has_data(idea)) else "unavailable",
            ),
            ReportSection(
                number=6,
                title="Competitor Analysis",
                content=_as_text(
                    comp.get("summary") or comp.get("overview"),
                    "No competitor analysis available." if not competitor_rows else "Identified key market competitors:",
                ),
                table_headers=["Competitor", "Overview", "Strengths / Differentiator"]
                if competitor_rows
                else [],
                table_rows=competitor_rows,
                status="available" if _has_data(comp) else "unavailable",
            ),
            ReportSection(
                number=7,
                title="Competitive Differentiation",
                content=_as_text(
                    comp.get("differentiation")
                    or (gtm.get("market_positioning") or {}).get("differentiation")
                    if isinstance(gtm.get("market_positioning"), dict)
                    else None,
                    "Competitive differentiation analysis not available.",
                ),
                status="available"
                if (comp.get("differentiation") or gtm.get("market_positioning"))
                else "unavailable",
            ),
            ReportSection(
                number=8,
                title="MVP Feature Recommendations",
                content=_as_text(
                    mvp.get("summary") or mvp.get("overview"),
                    "MVP feature recommendations not available."
                    if not _has_data(mvp)
                    else "Prioritized features recommended for the initial MVP release:",
                ),
                bullets=_as_bullets(
                    mvp.get("core_features")
                    or mvp.get("features")
                    or mvp.get("must_have")
                    or []
                ),
                status="available" if _has_data(mvp) else "unavailable",
            ),
            ReportSection(
                number=9,
                title="Go-To-Market Strategy",
                content=_as_text(
                    (gtm.get("market_positioning") or {}).get("positioning")
                    if isinstance(gtm.get("market_positioning"), dict)
                    else gtm.get("summary"),
                    "Go-To-Market strategy was not available.",
                ),
                bullets=_as_bullets(
                    gtm.get("acquisition_channels")
                    or gtm.get("channels")
                    or gtm.get("launch_plan")
                    or []
                ),
                status="available" if _has_data(gtm) else "unavailable",
            ),
            ReportSection(
                number=10,
                title="SWOT Analysis",
                content="Structured evaluation of internal and external strategic factors."
                if swot_rows
                else "SWOT analysis data was not available.",
                table_headers=["Category", "Key Factors"] if swot_rows else [],
                table_rows=swot_rows,
                status="available" if swot_rows else "unavailable",
            ),
            ReportSection(
                number=11,
                title="Risk Assessment and Mitigation",
                content=_as_text(
                    swot.get("risk_summary"),
                    "Key risks and suggested mitigations based on SWOT & Risk analysis."
                    if swot.get("risks")
                    else "Risk assessment details were not available.",
                ),
                bullets=_as_bullets(swot.get("risks") or []),
                status="available" if _has_data(swot.get("risks")) else "unavailable",
            ),
            ReportSection(
                number=12,
                title="Final Recommendations and Conclusion",
                content=conclusion,
                status="available",
            ),
        ]

        return StartupReportResponse(
            startup_name=startup_name,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            executive_summary=exec_summary,
            sections=sections,
            limitations=limitations,
            missing_agents=missing_agents,
        )