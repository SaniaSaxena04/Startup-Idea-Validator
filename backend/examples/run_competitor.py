"""Run from backend: python -m examples.run_competitor [--live] [--without-context]."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from dotenv import load_dotenv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Call Tavily and Gemini (uses API quota)")
    parser.add_argument("--without-context", action="store_true")
    parser.add_argument("--idea", type=Path, help="JSON file matching IdeaExtractResponse")
    parser.add_argument("--market-context", type=Path, help="Karen's output JSON file")
    args = parser.parse_args()
    if not args.live and (args.idea or args.market_context):
        parser.error("Custom input files require --live; offline data is deliberately fictional.")
    if args.without_context and args.market_context:
        parser.error("Choose --without-context or --market-context, not both.")

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    from app.agents.competitor_agent import analyze_competitors
    from app.schemas.idea_schema import IdeaExtractResponse

    fixture = json.loads(Path(__file__).with_name("competitor_fixture.json").read_text(encoding="utf-8"))
    idea_data = json.loads(args.idea.read_text(encoding="utf-8")) if args.idea else fixture["idea"]
    idea = IdeaExtractResponse.model_validate(idea_data)
    # Never pass fictional Karen data as real context during a live run.
    context = None if args.live or args.without_context else fixture["market_context"]
    if args.market_context:
        context = json.loads(args.market_context.read_text(encoding="utf-8"))
    if args.live:
        result = analyze_competitors(idea, context)
    else:
        client = Mock()
        client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(fixture["llm_output"]))
        with (
            patch("app.agents.competitor_agent.create_tavily_client"),
            patch("app.agents.competitor_agent.search_web", return_value=fixture["search_results"]),
            patch("app.agents.competitor_agent.GeminiIdeaExtractor._get_client", return_value=client),
        ):
            result = analyze_competitors(idea, context)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
