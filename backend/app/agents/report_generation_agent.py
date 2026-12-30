import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.schemas.report_schema import (
    ReportGenerationRequest,
    ReportSection,
    StartupReportResponse,
)

logger = logging.getLogger(__name__)


def _is_meaningful(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        cleaned = value.strip()
        return bool(cleaned) and cleaned.lower() not in {
            "n/a",
            "na",
            "none",
            "null",
            "unknown",
            "not specified",
        }
    if isinstance(value, (list, tuple, set)):
        return any(_is_meaningful(item) for item in value)
    if isinstance(value, dict):
        return any(_is_meaningful(v) for v in value.values())
    return True


def _has_data(obj: Any) -> bool:
    return _is_meaningful(obj)


def _first_present(mapping: Any, keys: List[str]) -> Any:
    if not isinstance(mapping, dict):
        return None
    for key in keys:
        if key in mapping and _is_meaningful(mapping[key]):
            return mapping[key]
    return None


def _dig(mapping: Any, paths: List[List[str]]) -> Any:
    for path in paths:
        cur = mapping
        matched = True
        for key in path:
            if isinstance(cur, dict) and key in cur:
                cur = cur[key]
            else:
                matched = False
                break
        if matched and _is_meaningful(cur):
            return cur
    return None


def _format_item_text(item: Any) -> str:
    if item is None:
        return ""
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, (int, float, bool)):
        return str(item)
    if isinstance(item, list):
        parts = [_format_item_text(entry) for entry in item]
        return "; ".join(p for p in parts if p)
    if isinstance(item, dict):
        title = _first_present(
            item,
            [
                "name",
                "title",
                "feature",
                "feature_name",
                "risk",
                "channel",
                "phase",
                "segment",
                "category",
            ],
        )
        detail = _first_present(
            item,
            [
                "description",
                "summary",
                "details",
                "rationale",
                "overview",
                "mitigation",
                "impact",
                "notes",
            ],
        )
        meta = _first_present(
            item,
            ["priority", "severity", "likelihood", "effort", "timeline", "pricing"],
        )
        segments: List[str] = []
        if title:
            segments.append(str(title).strip())
        if meta:
            segments.append(f"[{str(meta).strip()}]")
        if detail:
            segments.append(str(detail).strip())
        if segments:
            if title and detail and len(segments) == 2:
                return f"{segments[0]} — {segments[1]}"
            return " ".join(segments)

        pairs = [
            f"{k.replace('_', ' ').title()}: {_format_item_text(v)}"
            for k, v in item.items()
            if _is_meaningful(v)
        ]
        return "; ".join(pairs)
    return str(item).strip()


def _as_text(value: Any, fallback: str = "Not available from upstream agent.") -> str:
    if not _is_meaningful(value):
        return fallback
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        items = [_format_item_text(entry) for entry in value]
        items = [i for i in items if i]
        return "; ".join(items) if items else fallback
    if isinstance(value, dict):
        preferred = _first_present(
            value,
            [
                "summary",
                "overview",
                "executive_summary",
                "opportunity_summary",
                "market_summary",
                "gtm_summary",
                "risk_summary",
                "description",
                "analysis",
                "positioning",
                "text",
            ],
        )
        if isinstance(preferred, str) and preferred.strip():
            return preferred.strip()

        lines: List[str] = []
        for k, v in value.items():
            if k in {"errors", "limitations", "status", "raw_response", "debug"}:
                continue
            formatted = _format_item_text(v)
            if formatted:
                lines.append(f"{k.replace('_', ' ').title()}: {formatted}")
        return "\n".join(lines) if lines else fallback
    return str(value).strip() or fallback


def _as_bullets(value: Any, limit: int = 12) -> List[str]:
    if not _is_meaningful(value):
        return []
    if isinstance(value, list):
        bullets: List[str] = []
        for item in value[:limit]:
            formatted = _format_item_text(item)
            if formatted:
                bullets.append(formatted)
        return bullets
    if isinstance(value, dict):
        bullets = []
        for k, v in value.items():
            if k in {"errors", "limitations", "status"}:
                continue
            formatted = _format_item_text(v)
            if formatted:
                bullets.append(f"{k.replace('_', ' ').title()}: {formatted}")
            if len(bullets) >= limit:
                break
        return bullets
    if isinstance(value, str):
        lines = [line.strip("- •*").strip() for line in value.splitlines() if line.strip()]
        return lines[:limit]
    return []


def _extract_tam_sam_som_rows(mo: Dict[str, Any], mr: Dict[str, Any]) -> List[List[str]]:
    sources = [mo, mr]
    specs: List[Tuple[str, List[List[str]]]] = [
        (
            "TAM (Total Addressable Market)",
            [
                ["tam"],
                ["market_sizing", "tam"],
                ["sizing", "tam"],
                ["market_size", "tam"],
                ["estimates", "tam"],
            ],
        ),
        (
            "SAM (Serviceable Addressable Market)",
            [
                ["sam"],
                ["market_sizing", "sam"],
                ["sizing", "sam"],
                ["market_size", "sam"],
                ["estimates", "sam"],
            ],
        ),
        (
            "SOM (Serviceable Obtainable Market)",
            [
                ["som"],
                ["market_sizing", "som"],
                ["sizing", "som"],
                ["market_size", "som"],
                ["estimates", "som"],
            ],
        ),
    ]
    rows: List[List[str]] = []
    for label, paths in specs:
        val = None
        for src in sources:
            val = _dig(src, paths)
            if val is not None:
                break
        if val is not None:
            rows.append([label, _format_item_text(val)[:300]])
    return rows


def _normalize_swot(swot_raw: Any) -> Dict[str, Any]:
    if not isinstance(swot_raw, dict):
        return {}
    merged: Dict[str, Any] = dict(swot_raw)
    nested = swot_raw.get("swot")
    if isinstance(nested, dict):
        for k, v in nested.items():
            if k not in merged or not _is_meaningful(merged[k]):
                merged[k] = v
    return merged


def _unwrap_mvp_payload(mvp_raw: Any) -> Dict[str, Any]:
    if isinstance(mvp_raw, list):
        return {"core_features": mvp_raw}
    if not isinstance(mvp_raw, dict):
        return {}
    mvp = dict(mvp_raw)
    feature_keys = [
        "must_have_features",
        "should_have_features",
        "nice_to_have_features",
        "core_features",
        "mvp_features",
        "recommended_features",
        "prioritized_features",
        "features",
        "must_have",
        "items",
    ]
    if _first_present(mvp, feature_keys) is None:
        for key in ("mvp_recommendations", "mvp", "data", "result", "output", "payload"):
            inner = mvp.get(key)
            if isinstance(inner, list):
                return {"core_features": inner}
            if isinstance(inner, dict):
                mvp = dict(inner)
                break
    return mvp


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
            "You are a senior startup analyst writing for founders and investors. "
            "Using ONLY the validated agent findings below, return STRICT JSON with keys "
            '"executive_summary" and "conclusion":\n'
            "1) executive_summary: 4-6 crisp, high-signal sentences covering the core problem/solution, "
            "market validation, competitive differentiation, and key caveats.\n"
            "2) conclusion: 3-5 concrete, actionable next steps grounded in the MVP scope, "
            "go-to-market plan, and risk mitigations.\n"
            "Rules: DO NOT invent statistics, competitors, or claims absent from FINDINGS. "
            "Briefly acknowledge any missing or incomplete agents.\n\n"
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
        if (
            isinstance(idea, dict)
            and isinstance(idea.get("idea"), dict)
            and not _first_present(idea, ["problem", "solution", "industry"])
        ):
            idea = idea["idea"]

        startup_name = (
            _first_present(idea, ["startup_name", "name", "title"])
            or "Startup Idea Validation Report"
        )

        mr = payload.market_research if isinstance(payload.market_research, dict) else {}
        mo = payload.market_opportunity if isinstance(payload.market_opportunity, dict) else {}
        comp = payload.competitor_analysis if isinstance(payload.competitor_analysis, dict) else {}
        mvp = _unwrap_mvp_payload(payload.mvp_recommendations)
        gtm = payload.gtm_strategy if isinstance(payload.gtm_strategy, dict) else {}
        swot = _normalize_swot(payload.swot_analysis)

        missing_agents: List[str] = []
        limitations: List[str] = []

        if not _has_data(idea):
            missing_agents.append("Idea Extraction Agent")
        if not _has_data(mr):
            missing_agents.append("Market Research Agent")
        if not _has_data(mo):
            missing_agents.append("Market Opportunity Agent")
        if not _has_data(comp):
            missing_agents.append("Competitor Analysis Agent")
        if not _has_data(mvp):
            missing_agents.append("MVP Feature Recommendation Agent")
        if not _has_data(gtm):
            missing_agents.append("Go-To-Market Strategy Agent")
        if not _has_data(swot):
            missing_agents.append("SWOT & Risk Analysis Agent")

        if missing_agents:
            limitations.append(
                "The following agent outputs were unavailable or incomplete during report generation: "
                f"{', '.join(missing_agents)}."
            )

        for label, block in [
            ("Market Research", mr),
            ("Market Opportunity", mo),
            ("Competitor Analysis", comp),
            ("MVP Recommendations", mvp),
            ("GTM Strategy", gtm),
            ("SWOT & Risk", swot),
        ]:
            if isinstance(block, dict):
                for err in block.get("errors") or block.get("limitations") or []:
                    msg = _format_item_text(err)
                    if msg:
                        limitations.append(f"{label}: {msg}")

        # Section 2: Overview
        overview_text = _as_text(
            _first_present(
                idea,
                ["summary", "description", "idea_text", "solution", "proposed_solution"],
            ),
            fallback="",
        )
        region_value = (
            _first_present(idea, ["region", "geographic_scope", "location"])
            or "Not specified"
        )
        overview_bullets = [
            f"Industry: {_first_present(idea, ['industry']) or 'Not specified'}",
            f"Region: {region_value}",
            f"Business Model: {_first_present(idea, ['business_model', 'monetization']) or 'Not specified'}",
        ]
        target_aud = _first_present(idea, ["target_audience", "target_customers"])
        if target_aud:
            overview_bullets.append(f"Target Audience: {_format_item_text(target_aud)}")

        # Section 3: Problem & Solution
        problem_val = _first_present(idea, ["problem", "problem_statement", "pain_points"])
        solution_val = _first_present(
            idea, ["solution", "proposed_solution", "value_proposition"]
        )
        problem_solution_content = (
            f"Problem: {_as_text(problem_val)}\n\n"
            f"Proposed Solution: {_as_text(solution_val)}"
        )

        # Section 4: Market Research, TAM/SAM/SOM & Trends
        market_summary_val = _first_present(
            mo,
            [
                "summary",
                "opportunity_summary",
                "market_summary",
                "executive_summary",
                "overview",
                "analysis",
            ],
        ) or _first_present(
            mr,
            ["summary", "market_summary", "research_summary", "overview", "research"],
        )
        sizing_rows = _extract_tam_sam_som_rows(mo, mr)
        market_trends_val = _first_present(
            mo, ["market_trends", "trends", "key_trends", "drivers"]
        ) or _first_present(
            mr, ["market_trends", "trends", "key_insights", "insights", "findings"]
        )
        market_bullets = _as_bullets(market_trends_val)
        if not market_bullets:
            market_bullets = _as_bullets(
                _first_present(mo, ["key_insights", "insights", "opportunities"])
            )

        # Section 5: Target Customers & Buyer Segments
        segments_val = (
            _first_present(
                mo,
                ["customer_segments", "target_segments", "segments", "buyer_personas"],
            )
            or _first_present(mr, ["customer_segments", "segments"])
            or _dig(gtm, [["market_positioning", "target_market"], ["target_market"]])
        )
        target_market_text = _as_text(
            _first_present(mo, ["target_market", "target_audience"])
            or target_aud
            or segments_val,
            fallback="Target customer segments not yet generated.",
        )
        segment_bullets = _as_bullets(segments_val)

        # Section 6: Competitor Analysis
        raw_competitors = (
            _first_present(
                comp,
                ["competitors", "key_competitors", "direct_competitors", "alternatives"],
            )
            or []
        )
        competitor_rows: List[List[str]] = []
        if isinstance(raw_competitors, list):
            for c in raw_competitors[:12]:
                if isinstance(c, dict):
                    name = _first_present(c, ["name", "competitor", "company"]) or "N/A"
                    desc = (
                        _first_present(
                            c, ["description", "summary", "overview", "value_proposition"]
                        )
                        or "N/A"
                    )
                    diff = (
                        _first_present(
                            c,
                            [
                                "strengths",
                                "differentiator",
                                "advantage",
                                "moat",
                                "weaknesses",
                                "gaps",
                            ],
                        )
                        or "N/A"
                    )
                    competitor_rows.append(
                        [
                            _format_item_text(name)[:100],
                            _format_item_text(desc)[:240],
                            _format_item_text(diff)[:200],
                        ]
                    )
                elif _is_meaningful(c):
                    competitor_rows.append([_format_item_text(c)[:140], "N/A", "N/A"])

        comp_summary = _as_text(
            _first_present(comp, ["summary", "overview", "analysis", "landscape_summary"]),
            fallback=(
                "Identified key market competitors:"
                if competitor_rows
                else "No competitor analysis available."
            ),
        )

        # Section 7: Competitive Differentiation
        diff_val = (
            _first_present(
                comp,
                [
                    "differentiation",
                    "competitive_advantage",
                    "positioning",
                    "white_space",
                    "gaps",
                ],
            )
            or _first_present(mvp, ["competitor_differentiation"])
            or _first_present(
                gtm, ["differentiation", "unique_value_proposition", "positioning"]
            )
            or _dig(
                gtm,
                [
                    ["market_positioning", "differentiation"],
                    ["market_positioning", "positioning"],
                ],
            )
        )
        diff_content = _as_text(
            diff_val, fallback="Competitive differentiation analysis not available."
        )

        # Section 8: MVP Feature Recommendations
        mvp_overview = (
            mvp.get("mvp_overview") if isinstance(mvp.get("mvp_overview"), dict) else {}
        )
        mvp_desc = _first_present(mvp_overview, ["description"]) or _first_present(
            mvp, ["summary", "overview", "strategy", "rationale"]
        )

        mvp_bullets: List[str] = []
        for group_key in (
            "must_have_features",
            "should_have_features",
            "nice_to_have_features",
        ):
            mvp_bullets.extend(_as_bullets(mvp.get(group_key), limit=8))

        if not mvp_bullets:
            mvp_features_val = _first_present(
                mvp,
                [
                    "core_features",
                    "mvp_features",
                    "recommended_features",
                    "prioritized_features",
                    "features",
                    "must_have",
                    "items",
                ],
            ) or _dig(
                mvp,
                [
                    ["roadmap", "core_features"],
                    ["phases", "phase_1"],
                    ["phases", "phase1"],
                    ["mvp", "features"],
                ],
            )
            mvp_bullets = _as_bullets(mvp_features_val)

        for rec in _as_bullets(mvp.get("development_recommendations"), limit=5):
            mvp_bullets.append(f"Build Step: {rec}")

        mvp_content = _as_text(
            mvp_desc,
            fallback=(
                "Prioritized features recommended for the initial MVP release:"
                if mvp_bullets
                else "MVP feature recommendations not available."
            ),
        )

        # Section 9: Go-To-Market Strategy
        positioning_val = _dig(
            gtm, [["market_positioning", "positioning"], ["positioning", "statement"]]
        ) or _first_present(
            gtm, ["positioning", "gtm_summary", "summary", "overview", "strategy"]
        )
        gtm_bullets: List[str] = []
        channels_val = _first_present(
            gtm,
            [
                "acquisition_channels",
                "marketing_channels",
                "channels",
                "distribution_channels",
            ],
        )
        if channels_val:
            gtm_bullets.append(f"Channels: {_format_item_text(channels_val)}")

        pricing_val = _first_present(
            gtm,
            ["pricing_strategy", "pricing", "monetization_strategy", "monetization"],
        )
        if pricing_val:
            gtm_bullets.append(f"Pricing Strategy: {_format_item_text(pricing_val)}")

        launch_val = _first_present(
            gtm, ["launch_plan", "go_live_plan", "phases", "milestones", "roadmap"]
        )
        if launch_val:
            gtm_bullets.append(f"Launch Plan: {_format_item_text(launch_val)}")

        for extra in _as_bullets(
            _first_present(gtm, ["key_actions", "recommendations", "tactics"]), limit=5
        ):
            gtm_bullets.append(extra)

        gtm_content = _as_text(
            positioning_val,
            fallback=(
                "Go-To-Market strategy details:"
                if gtm_bullets
                else "Go-To-Market strategy was not available."
            ),
        )

        # Section 10: SWOT Analysis
        swot_rows: List[List[str]] = []
        if isinstance(swot, dict):
            for category in ("strengths", "weaknesses", "opportunities", "threats"):
                vals = _as_bullets(swot.get(category), limit=6)
                if vals:
                    swot_rows.append([category.title(), "; ".join(vals)])

        # Section 11: Risk Assessment & Mitigation
        risks_val = _first_present(
            swot, ["risks", "key_risks", "risk_register", "identified_risks"]
        )
        risk_bullets = _as_bullets(risks_val)
        risk_content = _as_text(
            _first_present(swot, ["risk_summary", "mitigation_summary", "overall_risk_level"]),
            fallback=(
                "Key risks and suggested mitigations based on SWOT & Risk analysis:"
                if risk_bullets
                else "Risk assessment details were not available."
            ),
        )

        # Optional Gemini synthesis with deterministic fallback
        default_exec = (
            f"This report consolidates the multi-agent validation findings for {startup_name}. "
            "It evaluates market opportunity, competitive landscape, target customer segments, "
            "MVP priorities, go-to-market strategy, SWOT factors, and key execution risks."
        )
        default_conclusion = (
            "Proceed with validating core user assumptions using the prioritized MVP scope, "
            "monitor the identified risks and competitor responses, and re-run any missing "
            "research agents before committing full engineering resources."
        )

        context_for_llm = json.dumps(
            {
                "startup_name": startup_name,
                "idea": idea,
                "market_sizing_rows": sizing_rows,
                "market_summary": market_summary_val,
                "competitors_count": len(competitor_rows),
                "mvp_features_count": len(mvp_bullets),
                "gtm_summary": gtm_content,
                "swot_available": bool(swot_rows),
                "risks_count": len(risk_bullets),
                "missing_agents": missing_agents,
            },
            ensure_ascii=False,
        )
        ai_synth = self._synthesize_with_gemini(context_for_llm)
        exec_summary = (ai_synth or {}).get("executive_summary") or default_exec
        conclusion = (ai_synth or {}).get("conclusion") or default_conclusion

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
                content=problem_solution_content,
                status="available" if _has_data(idea) else "unavailable",
            ),
            ReportSection(
                number=4,
                title="Market Research and Opportunity Analysis",
                content=_as_text(
                    market_summary_val,
                    fallback="Market research or opportunity data was not available for this run.",
                ),
                bullets=market_bullets,
                table_headers=["Metric", "Estimate"] if sizing_rows else [],
                table_rows=sizing_rows,
                status=(
                    "available"
                    if (_has_data(mr) or _has_data(mo) or sizing_rows)
                    else "unavailable"
                ),
            ),
            ReportSection(
                number=5,
                title="Target Customers and Buyer Segments",
                content=target_market_text,
                bullets=segment_bullets,
                status=(
                    "available"
                    if (_has_data(mo) or _has_data(idea) or segment_bullets)
                    else "unavailable"
                ),
            ),
            ReportSection(
                number=6,
                title="Competitor Analysis",
                content=comp_summary,
                table_headers=(
                    ["Competitor", "Overview", "Strengths / Differentiator"]
                    if competitor_rows
                    else []
                ),
                table_rows=competitor_rows,
                status=(
                    "available" if (_has_data(comp) or competitor_rows) else "unavailable"
                ),
            ),
            ReportSection(
                number=7,
                title="Competitive Differentiation",
                content=diff_content,
                status="available" if _is_meaningful(diff_val) else "unavailable",
            ),
            ReportSection(
                number=8,
                title="MVP Feature Recommendations",
                content=mvp_content,
                bullets=mvp_bullets,
                status="available" if (_has_data(mvp) or mvp_bullets) else "unavailable",
            ),
            ReportSection(
                number=9,
                title="Go-To-Market Strategy",
                content=gtm_content,
                bullets=gtm_bullets,
                status="available" if (_has_data(gtm) or gtm_bullets) else "unavailable",
            ),
            ReportSection(
                number=10,
                title="SWOT Analysis",
                content=(
                    "Structured evaluation of internal and external strategic factors."
                    if swot_rows
                    else "SWOT analysis data was not available."
                ),
                table_headers=["Category", "Key Factors"] if swot_rows else [],
                table_rows=swot_rows,
                status="available" if swot_rows else "unavailable",
            ),
            ReportSection(
                number=11,
                title="Risk Assessment and Mitigation",
                content=risk_content,
                bullets=risk_bullets,
                status="available" if risk_bullets else "unavailable",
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