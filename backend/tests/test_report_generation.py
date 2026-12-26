from app.agents.report_generation_agent import ReportGenerationAgent
from app.schemas.report_schema import ReportGenerationRequest
from app.services.pdf_service import build_report_pdf


def test_report_with_missing_agents_is_graceful():
    agent = ReportGenerationAgent()
    report = agent.generate(
        ReportGenerationRequest(
            startup_idea={"name": "FarmConnect", "problem": "High middlemen margins"}
        )
    )
    assert report.startup_name == "FarmConnect"
    assert len(report.sections) == 12
    assert len(report.missing_agents) > 0


def test_pdf_generation_produces_valid_pdf_bytes():
    agent = ReportGenerationAgent()
    report = agent.generate(
        ReportGenerationRequest(
            extracted_idea={
                "startup_name": "FarmConnect",
                "summary": "AI-driven agri supply chain platform." * 30,
                "industry": "Agriculture",
                "region": "India",
            },
            competitor_analysis={
                "competitors": [
                    {"name": "DeHaat", "description": "Full-stack agri platform", "strengths": "Wide network"}
                ]
            },
            swot_analysis={
                "strengths": ["Direct farmer access"],
                "weaknesses": ["Cold chain logistics"],
                "opportunities": ["B2B restaurant demand"],
                "threats": ["Price volatility"],
                "risks": ["Regional adoption lag"],
            },
        )
    )
    pdf_bytes = build_report_pdf(report)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000