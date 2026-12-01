import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()


class CompetitorItem(BaseModel):
    name: str = Field(...)
    category: str = Field(...)
    summary: str = Field(...)
    key_features: List[str] = Field(...)
    strengths: List[str] = Field(...)
    weaknesses: List[str] = Field(...)


class CompetitorAnalysisOutput(BaseModel):
    competitors: List[CompetitorItem] = Field(...)
    feature_comparison: List[Dict[str, Any]] = Field(...)
    market_gaps: List[str] = Field(...)
    differentiation_suggestions: List[str] = Field(...)
    limitations: List[str] = Field(...)


def analyze_competitors(
    idea_name: str,
    description: str,
    target_audience: str,
    industry: str,
    location: str = "Global",
    solution: Optional[str] = None,
    business_model: Optional[str] = None,
    keywords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    scope = (location or "Global").strip() or "Global"
    errors: List[Dict[str, str]] = []

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    if api_key and api_key != "your_gemini_api_key_here":
        try:
            client = genai.Client(api_key=api_key)
            prompt = f"""
You are a Competitive Intelligence Analyst for Team Draco.
Identify realistic direct, indirect, or adjacent competitors and analyze how the proposed startup can differentiate.
Do NOT fabricate fake metrics or guarantee exact company coverage; note uncertainties clearly.

STARTUP DETAILS:
- Idea Name: {idea_name}
- Description / Problem: {description}
- Proposed Solution: {solution or description}
- Target Audience: {target_audience}
- Industry: {industry}
- Business Model: {business_model or "Not specified"}
- Location / Scope: {scope}
- Keywords: {", ".join(keywords) if keywords else "None"}
""".strip()

            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CompetitorAnalysisOutput,
                    temperature=0.25,
                ),
            )

            if response.text:
                parsed = CompetitorAnalysisOutput.model_validate(json.loads(response.text))
                return {
                    "analyzed_at": datetime.now(timezone.utc).isoformat(),
                    "location": scope,
                    "competitors": [c.model_dump() for c in parsed.competitors],
                    "feature_comparison": parsed.feature_comparison,
                    "gaps": parsed.market_gaps,
                    "differentiation_suggestions": parsed.differentiation_suggestions,
                    "limitations": parsed.limitations or [
                        f"Competitor landscape is scoped to {scope} and should be cross-checked against live search results."
                    ],
                    "errors": errors,
                }
        except Exception as exc:
            errors.append({
                "stage": "competitor_agent",
                "message": str(exc),
            })
    else:
        errors.append({
            "stage": "competitor_agent",
            "message": "GEMINI_API_KEY not configured; using structured baseline fallback.",
        })

    return {
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "location": scope,
        "competitors": [],
        "feature_comparison": [],
        "gaps": [
            f"Tailored workflows for {target_audience} within {scope}",
            f"Transparent pricing aligned with {business_model or 'user value'}",
        ],
        "differentiation_suggestions": [
            f"Focus initially on {target_audience} with clear onboarding around: {solution or description}",
        ],
        "limitations": [
            "Fallback competitor output returned; verify live alternatives via web search.",
        ],
        "errors": errors,
    }
