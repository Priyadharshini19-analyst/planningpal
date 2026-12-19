# PlanningPal

**Ask plain-English questions about Irish planning applications and get exact, checkable answers.**

Housing is Ireland's biggest issue, and every new home starts as a planning application. The government publishes every application as [open data](https://data.gov.ie/dataset/national-planning-applications), but it is hundreds of thousands of rows, and every council records decisions differently. PlanningPal turns that into something you can simply ask:

> _"Which Galway council refuses more apartment applications?"_
>
> Galway County Council refused 40 of 141 apartment applications (66% granted); Galway City Council refused 16 of 96 (82% granted). [Galway County Council 2460072] …

![tests](https://github.com/Priyadharshini19-analyst/planningpal/actions/workflows/tests.yml/badge.svg)

## How it works

```
 question ─► AI: plan ─► filters (JSON) ─► SQLite: search + count ─► AI: answer with citations ─► web app
                                              ▲
 government open data ─► ingest + clean ──────┘   (applicant names are never downloaded)
```

1. **Ingest** (`ingest.py`): downloads applications from the government's ArcGIS service page by page, cleans each council's wording into `granted / refused / pending / withdrawn / invalid / other`, and saves them into SQLite with a full-text index.
2. **Plan** (`ask.py`): the AI turns the question into filters, forced into a strict JSON schema. Council names are an enum of real councils in the database, then double-checked in code.
3. **Count** (`db.py`): plain SQL does the searching and counting. The AI never writes SQL and never does maths.
4. **Answer** (`ask.py`): the AI explains only the exact counts and sample applications it is given, citing application numbers.
5. **Web app** (`app.py`): Streamlit page with the answer, the filters the AI chose, a breakdown chart, a map and links to each council file.

## Design decisions

| Decision                                                 | Why                                                                             |
| -------------------------------------------------------- | ------------------------------------------------------------------------------- |
| The database counts, the AI only translates and explains | Exact numbers, no hallucinated statistics                                       |
| JSON-schema output for the plan step                     | Always valid, machine-readable filters                                          |
| `temperature = 0`                                        | Same question, same filters: testable                                           |
| Stats always cover all decisions                         | Fixes a real bug: a "refused only" filter made grant rates show 0%              |
| Data quality check (`stats.py --check-other`)            | Found 910 "N/A" decisions that meant "pending"                                  |
| Pluggable AI (`call_llm`)                                | Gemini free tier or a fully local model via Ollama, one setting                 |
| Retries with exponential backoff, then a fallback model  | The free AI is sometimes overloaded (503); the app recovers instead of crashing |
| No applicant names or addresses                          | Privacy by design: we never request those columns                               |
| Parameterised SQL + allow-listed groupings               | No SQL injection, even from AI output                                           |

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python ingest.py "Galway City Council" 2023-01-01      # load data (any council name works)
python search.py apartments --decision refused          # keyword search
python stats.py --by year                               # counts and grant rates

setx GEMINI_API_KEY "your-free-key-from-aistudio.google.com"   # then reopen the terminal
python ask.py "Which Galway council refuses more apartment applications?"

streamlit run app.py                                    # the web app
```

To run the AI fully offline instead: install [Ollama](https://ollama.com), run `ollama pull llama3.2`, then `setx PLANNINGPAL_LLM ollama`.

## Tests

```powershell
python -m pytest -v
```

The tests use a small fake database and a fake AI, so they run offline, free and identically every time. They include regression tests for both real bugs found during development. GitHub Actions runs them on every push.

## Limitations and next steps

- The data records decisions, not the planners' reasons. PlanningPal says so and links to the council file.
- Keyword search can't tell "new apartments" from "extension to an apartment". Semantic search with embeddings is next.
- Next: MCP server so AI assistants can query Irish planning data, pip-installable package, all 31 councils, demo video.

## Data and licence

Data: _National Planning Applications_, Department of Housing, Local Government and Heritage, via [data.gov.ie](https://data.gov.ie/dataset/national-planning-applications), CC BY 4.0. Not legal or planning advice.
Code: MIT.
