# ShopSphere - Agent Engineering Assignment (Q2)

Professional Python implementation of **Question 2** from `GenAI_Assignment.docx` using LangChain + LangGraph:

- Part A: Tool definitions, metadata inspection, basic ReAct-style agent
- Part B: Deep agent with real Tavily web search integration and policy reflection
- Part C: Multi-agent orchestration (product agent + order agent) with keyword routing

## Project structure

```text
shopsphare/
  src/shopsphere/
    tools.py
    agent_core.py
    deep_agent.py
    multi_agent.py
    main.py
    demo_app.py
    api.py
    guardrails.py
  tests/
    test_shopsphere.py
  requirements.txt
  pyproject.toml
```

## Setup

From the **repository root** (`shopsphare/`):

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

The editable install (`pip install -e .`) puts `shopsphere` on your Python path so `python -m shopsphere...` and `uvicorn shopsphere.api:app` work from the repo root. If you skip it, set `PYTHONPATH=src` for those commands (see below).

## Environment variables

Create `.env` in project root:

```env
TAVILY_API_KEY=your_tavily_api_key_here
GOOGLE_API_KEY=your_google_api_key_here
```

- `TAVILY_API_KEY` is used by `TavilySearchResults` in `src/shopsphere/deep_agent.py`.
- `GOOGLE_API_KEY` is used by `ChatGoogleGenerativeAI` in `src/shopsphere/deep_agent.py`.

## Run full assignment demo

From the repository root, with the venv activated:

```bash
python -m shopsphere.main
```

If you did **not** run `pip install -e .`, use:

```bash
PYTHONPATH=src python -m shopsphere.main
```

(On Windows PowerShell: `$env:PYTHONPATH="src"; python -m shopsphere.main`)

## Run frontend demo (Streamlit)

From the repository root (path is relative to that directory):

```bash
python -m streamlit run src/shopsphere/demo_app.py
```

## Run as real-time app (API + UI)

Start backend API from the repository root:

```bash
uvicorn shopsphere.api:app --reload
```

Without `pip install -e .`:

```bash
PYTHONPATH=src uvicorn shopsphere.api:app --reload
```

Start Streamlit UI in a **second** terminal (same cwd):

```bash
python -m streamlit run src/shopsphere/demo_app.py
```

This gives you a real-time chat interface with:
- session-based history
- mode routing (`auto`, `basic`, `deep`, `orchestrator`)
- backend health check
- full latest agent payload for demo explainability

## Run tests

From the repository root:

```bash
pytest -q
```

If you skipped `pip install -e .`, run:

```bash
PYTHONPATH=src pytest -q
```

## Coverage against Q2 objectives

### Part A

- 4 tools implemented with typed signatures and rich docstrings:
  - `search_products`
  - `get_order_status`
  - `apply_coupon`
  - `get_store_hours`
- Metadata inspection available via `inspect_tool(...)` and printed in `run_part_a()`
- Agent factory `create_agent(tools, llm)` with:
  - `max_iterations=5`
  - `handle_parsing_errors=True`
- 3 required query scenarios executed with trace output

### Part B

- Deep agent adds `TavilySearchResults(max_results=3, include_domains, exclude_domains)`
- Deep agent loads keys from `.env` via `python-dotenv`
- Query scenarios implemented:
  - Local-only order status
  - Internet-only trend query
  - Compound Tavily -> product search -> coupon chain
- Includes a 200-word reflection (`part_b_reflection()`)

### Part C

- Monolith decomposed into:
  - `product_agent` (5 product tools)
  - `order_agent` (4 order tools)
- `keyword_router(query) -> "product" | "order"`
- `orchestrate(query)` dispatches and logs selected agent
- 5 scenario demo included in `run_part_c()`
- Architecture reflection embedded in runtime output

## Notes

- This implementation is deterministic and mock-data based for local reproducibility.
- It now uses LangChain + LangGraph primitives directly, with a deterministic fallback when no `GOOGLE_API_KEY` is available.

