# Competitor Discovery and Comparison Agent — Monika's Milestone 2 contribution

## What changed from the Milestone 1 ZIP

The downloaded ZIP contains idea submission, Gemini extraction, Gemini query generation,
Tavily research and React research displays. Monika's Milestone 1 responsibility was
the system architecture diagram; the other implementation tasks belonged to teammates.

The actual staging branch inspected on December 1, 2026 was at `cc490ce` (merge of PR #10).
It already contained initial Milestone 2 agents, sequential routing and competitor UI.
It also added `geographic_scope` to the idea model and declared Python >=3.12 in
`backend/pyproject.toml`. These facts supersede observations about the older ZIP.

This change updates the existing competitor agent to Sania's confirmed interface,
adds Tavily evidence and output validation, and updates its existing route call.
It does not implement Karen's agent, redesign the pipeline, or change the frontend.

## Exact integration contract

File: `backend/app/agents/competitor_agent.py`

```python
from app.schemas.idea_schema import IdeaExtractResponse
from app.agents.competitor_agent import analyze_competitors

def analyze_competitors(
    extracted_idea: IdeaExtractResponse,
    market_context: dict | None = None,
) -> dict:
    ...
```

This is synchronous: call it without `await`. Imports resolve when the working
directory is `backend`. No duplicate extraction schema was added.

Input model from current staging:

| Field | Type | Required/default |
| --- | --- | --- |
| startup_name | str | required |
| problem | str | required |
| solution | str | required |
| target_audience | str | required |
| industry | str | required |
| business_model | str | required |
| keywords | list[str] | [] |
| geographic_scope | str | Global |

Required fields can still contain `Not specified` from extraction. The competitor
agent requires a nonblank startup name and usable solution. It returns an input error
for the wrong object type or a missing/`Not specified` solution.

```python
idea = IdeaExtractResponse(
    startup_name="HostelBites",
    problem="Hostel students need affordable daily meals.",
    solution="A subscription meal delivery service for hostel students",
    target_audience="Hostel students",
    industry="FoodTech",
    business_model="Monthly meal subscriptions",
    geographic_scope="India",
)
without_context = analyze_competitors(idea)
# When Karen's real output is available:
# with_context = analyze_competitors(idea, market_context=karen_result)
```

These calls use external API quota. For JSON input, first use
`IdeaExtractResponse.model_validate(idea_json)`. Do not pass the original frontend
submission or the entire combined API response as `extracted_idea`.

## How Karen's context is used

Pass Karen's entire JSON output as `market_context`, or omit it/pass `None`.
The agent selects the following confirmed fields:

- `market_opportunity.industry`, `geographic_scope` and `trends`.
- `customer_segmentation.segments`: segment names, needs and pain points.
- Upstream `limitations` and `errors` trigger a caveat that context is provisional.

The current staging agent's older segment-list format is also accepted. Unknown keys,
null nested fields and missing optional context fields do not prevent analysis.
Market size, source-link-only entries and segmentation are not accepted as proof of
competitor claims. No fields are required from Karen to run this agent.

Geography policy: an explicit, non-Global extracted geography takes precedence.
Karen's geography narrows the default Global/unspecified scope. Conflicting explicit
geographies produce a limitation. Neither input is mutated.

Karen's example contains URLs but no reusable search snippets. The agent performs two
targeted Tavily searches. It does not pretend those source links are search evidence.
The pipeline still runs Milestone 1 research afterwards, so overlap across agents is
possible. A future shared research cache/input belongs to an agreed pipeline change.

## Workflow in plain language

1. Read the existing extracted idea and optional customer/geography context.
2. Build two focused competitor/alternative searches from those fields.
3. Reuse `create_tavily_client` and `search_web` from the Milestone 1 research agent.
4. Deduplicate result URLs; give Gemini at most ten results, each capped at 5,000 characters.
5. Reuse `GeminiIdeaExtractor` for configured Gemini credentials and model selection.
6. Ask Gemini for up to five relevant competitors and evidence-backed comparisons.
7. Validate the JSON using the output-only models in `competitor_schema.py`.
8. Reject unknown URLs, nonmatching quotes, unsupported company names and duplicates.
9. Return the analysis and any errors as an ordinary JSON-serializable dictionary.

The existing Gemini provider's `_get_client()` helper is reused, so that private
helper is a maintenance dependency. No separate API key configuration was introduced.
The agent uses a 60-second Gemini request timeout. Tavily's existing helper retains
its SDK timeout behavior. There is no application-level retry loop.

This is a backend service using search and an LLM; it is not model training and
does not require Colab, a GPU, or a new orchestration framework.

## Output and evidence rules

See `backend/examples/sample_competitor_output.json` for the complete generated
offline sample. All companies and claims in that sample are **fictional test data**.

Existing frontend-compatible fields are preserved: `analyzed_at`, `location`,
`competitors`, `feature_comparison`, `gaps`, `differentiation_suggestions`,
`limitations` and `errors`.

Additional fields are `status`, `startup_name`, `sources`, `search_queries`,
`competitive_insights`, and per-competitor `source_urls`/`evidence`/`website`/`relevance`.
Features, strengths and weaknesses remain lists of strings for the existing UI.
Detailed evidence includes the claim text, source URL and a matching source excerpt.
An unknown official website is `null`; an article URL is still available in sources.

| status | Meaning |
| --- | --- |
| success | Supported competitors returned with no local processing errors |
| partial | Supported competitors returned, but a search or evidence validation failed |
| no_results | Searches/analysis completed without identifying supported competitors |
| error | Invalid input, provider failure, invalid analysis, or all candidates rejected |

The same top-level keys exist for every status. Provider errors are sanitized and
do not return raw exception messages. Search sources survive Gemini failures.
Failures do not generate fallback market gaps or pretend that competition is absent.

Strengths are labelled interpretations. Weaknesses require an explicit reported
limitation; lack of a feature mention is not proof. Gaps and suggestions are labelled
hypotheses and link to retained competitors' evidence. Comparison rows pair the
startup's proposed solution with competitors' documented features, not invented
yes/no feature scores. Category and relevance remain AI interpretations.

The code checks provenance, not semantic truth: a matching excerpt cannot prove that
the model's paraphrase is correct, a source is reliable, a site is official, or a
company is relevant in the intended market. Live results require human review.
Strict excerpt/name matching may discard valid results. Search coverage is limited.

The existing frontend displays competitor cards and string insights. It does not
yet display every new evidence field; inspect full JSON in the runner or API docs.
The route surfaces error/partial/no-results notices through `competitor_error`.

## Run in VS Code on Monika's computer

The local repository is `D:\AI-Based Startup Idea Validator\Startup-Idea-Validator`.
Its local branch is `features/competitor-agent`, based on staging. Do not clone again
into this same directory or create the branch a second time.

1. Open that repository folder in VS Code (File > Open Folder).
2. Use Python: Select Interpreter and choose `backend\.venv\Scripts\python.exe`.
   A Python 3.12 environment with the existing requirements is already installed here.
3. Open the VS Code PowerShell terminal and run:

```powershell
Set-Location 'D:\AI-Based Startup Idea Validator\Startup-Idea-Validator\backend'
.\.venv\Scripts\python.exe -m examples.run_competitor
.\.venv\Scripts\python.exe -m examples.run_competitor --without-context
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The first two commands run fictional demos with and without Karen-shaped context.
The tests mock network calls. No credentials or charges are needed. Running the
agent file directly is not the example entry point; use the module command above.

For a fresh machine, install Python 3.12+ and create an environment from `backend`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The workspace-local Python runtime used for this development is outside Git in
`D:\AI-Based Startup Idea Validator\.tools`. It is not a project dependency to commit.

### Live competitor analysis

From `backend`, create `.env` only if one does not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` locally and set `GEMINI_API_KEY` and `TAVILY_API_KEY`. Keep the existing
`GEMINI_MODEL`, `MAX_RESULTS_PER_QUERY` and `SEARCH_DEPTH` settings unless the team
changes them. Never paste keys into chat, screenshots, source files or commits.

```powershell
.\.venv\Scripts\python.exe -m examples.run_competitor --live
```

This uses the sample startup idea and real APIs, without fictional market context.
For your own idea and Karen's real output, save JSON files and run:

```powershell
.\.venv\Scripts\python.exe -m examples.run_competitor --live --idea .\my_idea.json --market-context .\karen_output.json
```

Input file paths are relative to the terminal directory. Custom inputs require
`--live`; offline mode deliberately sticks to fictional fixtures. Review any saved
input/output for private data before staging files. Live calls use provider quota.

### Run the integrated application

For testing just this function, React and Uvicorn are unnecessary. For the full flow,
start the backend from `backend` after configuring `.env`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open http://localhost:8000/docs and use POST `/api/ideas/extract`. In a second terminal:

```powershell
Set-Location 'D:\AI-Based Startup Idea Validator\Startup-Idea-Validator\frontend'
npm ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

Use the frontend URL printed by Vite. The full endpoint already calls the competitor
agent after market opportunity analysis, and passes `None` if that upstream call fails.
An existing risk is the frontend's 60-second HTTP timeout: the sequential pipeline may
take longer. This change does not redesign timeouts or orchestration. Discuss that
with Sania if live integrated testing reaches this limit.

## Validation and limits

Validated on Python 3.12.16 with the repository's requirements, including
google-genai 1.5.0, Pydantic 2.10.4 and resolved tavily-python 0.8.5.

26 offline tests cover environment-loading order, the confirmed signature, Karen and legacy contexts, missing
context, input validation, deduplication, source preservation, unknown URLs/quotes,
partial/empty/failed searches, malformed Gemini JSON, API failures, SDK schema
serialization, the existing endpoint's context passing/research preservation, and the complete sequential pipeline using real agent functions with mocked provider responses.
The demo works both with and without context. The unchanged frontend production build passes, and its competitor component renders the sample success output and failure notice through React server-side rendering. No new runtime dependency was added.

Live research accuracy, API credentials/quota/model access, frontend visual behavior
and cross-domain acceptance have not been validated. Live credentials were not
configured during development. Offline fixtures do not measure competitor relevance.
Windows sandboxing initially stalled the API test's event-loop socket initialization;
the full offline suite passed when run outside that sandbox.

## Share with Sania

> The confirmed function is `def analyze_competitors(extracted_idea: IdeaExtractResponse, market_context: dict | None = None) -> dict` in `backend/app/agents/competitor_agent.py`. The model import is `app.schemas.idea_schema.IdeaExtractResponse`. Current staging adds optional/defaulted `geographic_scope` and requires Python >=3.12. The agent supports Karen's whole output or no context, uses its own targeted Tavily searches, and preserves the current frontend output fields while adding status and evidence. The route now passes the extracted model and optional market result. The full fictional sample is in `backend/examples/sample_competitor_output.json`. Offline tests pass; live research validation remains to be performed.

No blocking teammate schema question remains. Notify Sania about the independent
searches and the existing full-pipeline timeout risk; notify Karen that her confirmed
nested segmentation format is accepted alongside staging's older list format.

## Review, commit and PR to staging

Do not push directly to staging or main. The team later handles staging -> main.

1. Run the tests and a live example when credentials are available.
2. From the repository root, check `git branch --show-current` and `git status`.
3. Refresh the remote with `git fetch origin`. If staging advanced, review those
   changes and integrate them into this feature branch; do not overwrite teammate work.
4. Review `git diff` and all new files. Run `git diff --check`.
5. Stage only this task's files:

```powershell
git add backend/app/agents/competitor_agent.py backend/app/schemas/competitor_schema.py backend/app/routes/idea.py backend/examples backend/tests/test_competitor_agent.py docs/competitor-agent.md
git diff --cached --stat
git diff --cached
```

6. Verify no `.env`, keys, `.venv`, private inputs or generated private reports are staged.
7. Commit and push when ready:

```powershell
git commit -m "feat: align competitor agent with extracted idea and market context"
git push -u origin features/competitor-agent
```

8. Open a GitHub PR with **base: staging**, **compare: features/competitor-agent**.
   Request Sania's review; do not merge it yourself.

Suggested title: **Add evidence-backed competitor discovery with optional market context**

Suggested description:

> The existing competitor agent accepted separate fields and generated comparisons without retrieved evidence. This change accepts the shared IdeaExtractResponse and optional market context, researches competitors using the existing Tavily utilities, and validates Gemini output against retrieved URLs and excerpts. Existing frontend fields are preserved, and the route passes the shared model and market context.
>
> Validation: 26 offline tests passed on Python 3.12, including environment-loading order, SDK serialization and endpoint regression coverage. Fictional demo output and local run instructions are included. The frontend production build and competitor component server-side rendering checks pass. Live API accuracy and the browser flow with real providers have not been validated. The existing sequential pipeline's 60-second frontend timeout remains a live integration risk.

Milestone review explanation: "I implemented competitor discovery and comparison
using the team's existing extracted idea schema, Tavily search and Gemini. My agent
accepts optional market context, returns traceable competitor evidence and labelled
suggestions, and handles unavailable research without inventing results."
