# Tensile Search — Elastic Agent Builder

## What We Built

**Tensile Search** is a self-improving, multi-agent search infrastructure built on top of Elasticsearch 8.x. It takes any dataset — structured or unstructured — and makes it queryable through natural language, while continuously monitoring and improving its own search quality.

Instead of building a traditional search application where developers write queries manually, Tensile Search uses a pipeline of four specialized agents that work together:

1. A **Planner** figures out what the user is looking for
2. A **Search Agent** writes the actual Elasticsearch query
3. An **Indexing Agent** handles data ingestion with auto-schema detection
4. A **Reviewer** checks result quality and generates guardrail policies when things degrade

Every decision each agent makes is logged as an **evidence trace** back into Elasticsearch. This creates a full audit trail and enables the system to analyze its own performance over time.

---

## The Problem We're Solving

The Elasticsearch Agent Builder hackathon asks: *How can we build intelligent agents that leverage Elasticsearch's capabilities — search, ES|QL, and workflows — to create useful, real-world applications?*

The core problems we address:

1. **Search is hard to get right** — Writing good Elasticsearch queries requires deep DSL knowledge. Users want to type "hospitals in Mumbai with ICU" and get results, not write boolean queries with nested filters.

2. **Search quality degrades silently** — When results get worse, nobody notices until users complain. There's no built-in mechanism for search to monitor and fix itself.

3. **New data sources require manual effort** — Every new dataset needs a custom mapping, ingest pipeline, and query templates. This doesn't scale.

4. **No transparency in search decisions** — When a search returns bad results, there's no way to understand *why* the system made those decisions.

---

## How It Works — Technical Architecture

```
User Query (natural language)
         │
         ▼
┌─────────────────┐
│  Planner Agent   │ ─── Classifies intent (search_products, search_hospitals, analyze, index)
│                  │ ─── Discovers target index + schema via ES API
│                  │ ─── Builds multi-step execution plan
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Search Agent    │ ─── Translates NL → Elasticsearch DSL
│                  │ ─── Smart filters: price range, city, ICU, fuzzy match
│                  │ ─── Executes against real ES 8.17 cluster
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Reviewer Agent   │ ─── Verifies result quality (relevance scoring)
│                  │ ─── Flags zero-result or over-broad queries
│                  │ ─── Runs cross-agent performance analytics
│                  │ ─── Auto-generates guardrail policies for underperformers
└────────┬────────┘
         │
         ▼
    Evidence Trace
    (logged to ES)
```

### Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Search Engine | Elasticsearch 8.17.0 | Data storage, full-text search, aggregations |
| Query Language | ES DSL + ES\|QL-style aggregations | Query building, analytics |
| Gateway | FastAPI (Python) | REST API, agent orchestration |
| Data | 10,000 products + 1,100 hospitals | Real indexed datasets |
| Deployment | Docker Compose | Two-container stack (ES + Gateway) |
| Routing | Traefik reverse proxy | HTTPS, domain routing |

### Elasticsearch Indices

| Index | Documents | Purpose |
|-------|-----------|---------|
| `tensile-products` | 10,000 | E-commerce products (title, category, price, specs) |
| `tensile-hospitals` | 1,100 | Indian hospitals (name, city, departments, beds, ICU, geo) |
| `agent-evidence-traces` | Growing | Every agent decision with full reasoning |
| `agent-performance-metrics` | Growing | Latency, success rates, error counts per agent |
| `agent-guardrails-policies` | Auto-generated | Self-improvement policies from Reviewer Agent |

---

## The 4 Agents — What Each Does

### 1. Planner Agent
- **Input**: Raw user query string
- **Process**: Keyword-based intent classification → index discovery via ES count API → plan generation
- **Output**: Execution plan with intent, target index, index stats, and ordered steps
- **ES Tools Used**: `_count` API for index discovery

### 2. Search Agent  
- **Input**: Query + intent + target index from Planner
- **Process**: Builds Elasticsearch DSL dynamically based on intent
  - Products: `multi_match` on title/category/spec with `fuzziness: AUTO` + price range filters
  - Hospitals: `multi_match` on name/departments + term filters for city, ICU, ownership + range for beds
- **Output**: Search results with total count
- **ES Tools Used**: `_search` API with bool queries, range filters, term filters, fuzzy matching

### 3. Indexing Agent
- **Input**: Records + target index name
- **Process**: Auto-detects schema from first record → creates optimized mapping → bulk indexes → validates quality via count
- **Output**: Success/failure counts + quality score
- **ES Tools Used**: `_bulk` API, index creation with dynamic mappings, `_count` for validation

### 4. Reviewer Agent (Self-Improving)
- **Input**: Search results + original query
- **Process**: 
  - Verifies relevance (scoring based on result count)
  - Runs aggregation analytics across `agent-performance-metrics` index
  - For agents with <80% success rate: auto-generates guardrail policies
  - Stores policies in `agent-guardrails-policies` index
- **Output**: Relevance score, issues list, generated policies
- **ES Tools Used**: Aggregations (terms, avg, filter) for cross-agent analytics

---

## Evidence Traces — The Differentiator

Every agent action is logged to `agent-evidence-traces` with:

```json
{
  "trace_id": "uuid-per-request",
  "step_number": 1,
  "agent": "planner",
  "action": "classify_and_plan",
  "reasoning": "Classified 'Find hospitals in Mumbai with ICU' as 'search_hospitals'. Target index: tensile-hospitals. Stats: {'tensile-hospitals': 1100}. Built 4-step plan.",
  "details": { "intent": "search_hospitals", "steps": ["discover_schema", "build_location_query", "execute_search", "verify_results"] },
  "timestamp": "2026-02-27T16:03:41Z"
}
```

This means:
- Every decision is **auditable** — you can trace exactly why a bad result happened
- The Reviewer Agent can **analyze patterns** across all traces using ES aggregations
- Performance metrics feed the **self-improvement cycle** — agents that degrade get automatic guardrails

---

## Self-Improvement Cycle

```
Reviewer Agent runs every cycle:
  1. Query agent-performance-metrics using ES aggregations
  2. Calculate: success rate, avg latency, failure count per agent
  3. If any agent < 80% success rate:
     → Generate guardrail policy with:
        - Latency threshold (2x current avg)
        - Success rate floor (80%)
        - Error budget (20%)
     → Store policy in agent-guardrails-policies index
  4. Identify top action patterns via terms aggregation
```

This is what makes the system **self-improving** — it doesn't just search, it monitors its own quality and takes corrective action automatically.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Dashboard with search UI, agent cards, pipeline visualization |
| `GET` | `/health` | ES cluster health + all index document counts |
| `POST` | `/query` | Full agent pipeline: Planner → Search → Reviewer with evidence traces |
| `POST` | `/ingest` | Index new data with auto-schema detection |
| `GET` | `/analytics` | Agent performance analytics (real ES aggregations) |
| `GET` | `/evidence/{trace_id}` | Step-by-step evidence trace for any request |
| `POST` | `/self-improve` | Trigger self-improvement cycle (generate guardrail policies) |
| `GET` | `/agents` | List all agents with capabilities and tools |
| `GET` | `/docs` | Swagger UI (auto-generated) |

---

## How to Run It

### Prerequisites
- Docker & Docker Compose
- ~1GB RAM available (512MB for ES + gateway)

### Quick Start
```bash
cd /root/docker/esagent
docker compose up -d
# Wait ~60s for ES to start + data to index
# Open https://esagent.aidhunik.com
```

### Local Development
```bash
# Start ES only
docker compose up -d esagent-es

# Run gateway locally
cd gateway
pip install -r requirements.txt
ES_URL=http://localhost:9200 DATA_DIR=/path/to/data uvicorn main:app --port 8200 --reload
```

---

## Project Structure

```
es-agent-builder/
├── agent_builder/           # Python package (multi-agent framework)
│   ├── agents/              # Agent implementations
│   ├── tools/               # ES tools (search, esql, workflow)
│   ├── workflows/           # Workflow engine
│   └── evidence/            # Evidence tracker
├── gateway/                 # FastAPI gateway
│   └── main.py              # Self-contained gateway with all agents
├── data/
│   └── labelled_data/
│       ├── products/        # 10K products CSV
│       └── hospital/        # 1.1K hospitals CSV
├── docker/esagent/          # Production deployment
│   ├── docker-compose.yml   # ES + Gateway stack
│   └── gateway/
│       ├── Dockerfile
│       ├── main.py          # Production gateway
│       └── requirements.txt
├── DEMO_SCRIPT.md
└── README.md
```

---

## What Makes This Hackathon-Worthy

1. **Not just a wrapper** — The agents actually write different ES DSL based on intent. Hospital queries use geo filters and term queries. Product queries use fuzzy matching and range filters.

2. **Evidence traces are real** — Every step is logged to Elasticsearch with full reasoning. You can query the evidence index to understand any decision.

3. **Self-improvement is functional** — The Reviewer Agent runs real ES aggregations on performance metrics and generates actual guardrail policy documents.

4. **Real data, not mock** — 10,000 real products and 1,100 real hospitals with meaningful fields (prices, departments, beds, ICU status, geo coordinates).

5. **Production-deployed** — Live at https://esagent.aidhunik.com with HTTPS, health checks, and proper container orchestration.

---

## Team

**Team Tensile** — Elasticsearch Agent Builder Hackathon 2026
