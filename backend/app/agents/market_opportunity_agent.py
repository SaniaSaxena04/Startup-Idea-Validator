'''import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.schemas.idea_schema import IdeaExtractResponse

load_dotenv()


class MarketOpportunityOutput(BaseModel):
    market_opportunity: Dict[str, Any] = Field(
        ...,
        description="Market size context, growth drivers, and industry trends",
    )
    customer_segmentation: List[Dict[str, Any]] = Field(
        ...,
        description="Target customer segments, personas, pain points, and willingness to pay",
    )
    sources: List[Dict[str, str]] = Field(
        ...,
        description="Reference sources or evidence titles/URLs",
    )
    limitations: List[str] = Field(
        ...,
        description="Data caveats, assumptions, and verification limitations",
    )


def run_market_opportunity_analysis(
    idea: IdeaExtractResponse,
    geographic_scope: Optional[str] = None,
    research_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    scope = (geographic_scope or idea.geographic_scope or "Global").strip() or "Global"
    errors: List[Dict[str, str]] = []

    extracted_sources: List[Dict[str, str]] = []
    if isinstance(research_context, dict):
        for src in research_context.get("sources") or []:
            if isinstance(src, dict) and src.get("url"):
                extracted_sources.append({
                    "title": str(src.get("title") or "Research Source"),
                    "url": str(src.get("url")),
                })

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    if api_key and api_key != "your_gemini_api_key_here":
        try:
            client = genai.Client(api_key=api_key)
            prompt = f"""
You are a Market Opportunity & Customer Segmentation Analyst for Team Draco.
Analyze the startup idea below and produce grounded, non-hallucinated market opportunity and segmentation insights.
Do NOT invent exact TAM/SAM/SOM dollar figures unless supported by provided research context; explain qualitative market drivers, growth dynamics, and buyer segments clearly.

STARTUP IDEA:
- Name: {idea.startup_name}
- Problem: {idea.problem}
- Solution: {idea.solution}
- Target Audience: {idea.target_audience}
- Industry: {idea.industry}
- Business Model: {idea.business_model}
- Geographic Scope: {scope}
- Keywords: {", ".join(idea.keywords) if idea.keywords else "None"}

PRIOR RESEARCH CONTEXT (if any):
{json.dumps(research_context or {}, default=str)[:3000]}
""".strip()

            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MarketOpportunityOutput,
                    temperature=0.25,
                ),
            )

            if response.text:
                parsed = MarketOpportunityOutput.model_validate(json.loads(response.text))
                merged_sources = parsed.sources or extracted_sources
                limitations = parsed.limitations or [
                    "Estimates are directional and require primary customer interviews and verified industry reports.",
                    f"Scoped to {scope}; local regulatory and pricing dynamics may vary.",
                ]
                return {
                    "analyzed_at": datetime.now(timezone.utc).isoformat(),
                    "geographic_scope": scope,
                    "market_opportunity": parsed.market_opportunity,
                    "customer_segmentation": parsed.customer_segmentation,
                    "sources": merged_sources,
                    "limitations": limitations,
                    "errors": errors,
                }
        except Exception as exc:
            errors.append({
                "stage": "market_opportunity_agent",
                "message": str(exc),
            })
    else:
        errors.append({
            "stage": "market_opportunity_agent",
            "message": "GEMINI_API_KEY not configured; using structured baseline fallback.",
        })

    return {
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "geographic_scope": scope,
        "market_opportunity": {
            "overview": f"Opportunity in {idea.industry} ({scope}) addressing: {idea.problem}",
            "value_proposition": idea.solution,
            "business_model": idea.business_model,
            "key_trends": idea.keywords,
        },
        "customer_segmentation": [
            {
                "segment": idea.target_audience,
                "core_pain_point": idea.problem,
                "proposed_solution": idea.solution,
                "priority": "Primary",
            }
        ],
        "sources": extracted_sources,
        "limitations": [
            "Baseline structured output generated without verified third-party market sizing reports.",
            f"Scoped to {scope}; validate segment willingness to pay before scaling.",
        ],
        "errors": errors,
    }
'''