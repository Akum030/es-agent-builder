# Tensile Search — Self-Improving Multi-Agent Search Infrastructure

> Built for the **[Elasticsearch Agent Builder Hackathon](https://elasticsearch.devpost.com/)** — a multi-agent system where AI agents coordinate, self-improve, and explain every decision through ES|QL evidence traces.

![Architecture](docs/architecture.png)

## What It Does

Tensile Search is a **zero-code AI search infrastructure** where four specialized agents — Planner, Search, Indexing, and Reviewer — collaborate to handle any data task. The system uses **Elastic Agent Builder** to define agents with ES|QL tools and Elastic Workflows, creating a self-improving loop where agents monitor their own performance, detect anomalies, and auto-generate guardrail policies.

### Key Innovation: Self-Improving Agents with ES|QL Evidence Traces

Every agent action is logged as an **evidence trace** in Elasticsearch. The Reviewer Agent periodically runs **ES|QL analytics** across these traces to:
- Detect performance degradation (query latency spikes, relevance drops)
- Auto-generate guardrail policies for underperforming agents
- Surface optimization recommendations
- Verify correctness of search and indexing results

This creates a **continuous improvement cycle** powered entirely by Elasticsearch's own analytics capabilities.

---

## Architecture

```
User Request
     │
     ▼
┌─────────────┐
│   Gateway    │  FastAPI REST API
│   (Port 8000)│  Exposes agent pipeline via HTTP
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  Orchestrator │  Coordinates agent lifecycle
└──────┬───────┘
       │
       ▼
┌──────────────┐     ┌──────────────┐
│   Planner    │────▶│  Search OR   │
│   Agent      │     │  Indexing     │
│              │     │  Agent        │
│  • Classify  │     │              │
│  • Discover  │     │  • ES|QL     │
│  • Plan      │     │  • DSL       │
└──────────────┘     │  • Bulk API  │
                     └──────┬───────┘
                            │
                            ▼
                     ┌──────────────┐
                     │  Reviewer    │
                     │  Agent       │
                     │              │
                     │  • Verify    │
                     │  • Analyze   │
                     │  • Improve   │
                     └──────┬───────┘
                            │
                            ▼
                     ┌──────────────┐
                     │  Evidence    │
                     │  Traces (ES) │
                     │              │
                     │  Every step  │
                     │  is logged   │
                     └──────────────┘
```

### Agents

| Agent | Role | Tools | Wow Factor |
|-------|------|-------|------------|
| **Planner** | Classifies intent, discovers data, creates plans | ES\|QL, Search | Auto-discovers schemas before planning |
| **Search** | NL → Elasticsearch DSL/ES\|QL, ranked results | ES\|QL, Search | Multi-strategy query building with fuzzy fallback |
| **Indexing** | Schema detection, bulk indexing, quality validation | ES\|QL, Search, Workflows | Auto-generates optimized mappings with edge_ngram |
| **Reviewer** | Self-improvement, anomaly detection, guardrails | ES\|QL, Search, Workflows | **Auto-generates guardrail policies from analytics** |

### Elastic Workflows

| Workflow | Purpose | Trigger |
|----------|---------|---------|
| `data_ingestion.yaml` | End-to-end ingestion with validation | Manual / Indexing Agent |
| `search_optimization.yaml` | Detect and fix slow/poor queries | Hourly schedule |
| `self_improvement.yaml` | Cross-agent performance analysis | Every 6h / Alert |

---

## Quick Start

### Option 1: Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/Amit07-Kumar/es-agent-builder.git
cd es-agent-builder

# Configure environment
cp .env.example .env
# Edit .env with your Elasticsearch credentials

# Start the full stack
docker compose up -d

# Wait for services to be healthy (~60s)
docker compose ps

# Test the gateway
curl http://localhost:8000/health
```

### Option 2: Local Development

```bash
# Prerequisites: Python 3.11+, Elasticsearch 8.x running

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env: set ES_URL, ES_USERNAME, ES_PASSWORD

# Start the gateway
uvicorn gateway.main:app --host 0.0.0.0 --port 8000 --reload
```

### Option 3: Elastic Cloud

```bash
# Set your Elastic Cloud credentials
export ES_CLOUD_ID="your-deployment:..."
export ES_API_KEY="your-api-key"
export KIBANA_URL="https://your-kibana.elastic-cloud.com"

# Start the gateway
uvicorn gateway.main:app --host 0.0.0.0 --port 8000
```

---

## API Reference

### Process a Query

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Find affordable hospitals near Delhi with good ratings",
    "trace": true
  }'
```

**Response:**
```json
{
  "request_id": "uuid",
  "status": "completed",
  "plan": {
    "intent": "search",
    "steps": ["discover_schema", "build_query", "execute_search"]
  },
  "results": {
    "hits": ["..."],
    "total": 15
  },
  "evidence_trace": [
    {"step": 1, "agent": "planner", "action": "classify_intent", "reasoning": "..."},
    {"step": 2, "agent": "search", "action": "build_query", "reasoning": "..."},
    {"step": 3, "agent": "reviewer", "action": "verify_results", "reasoning": "..."}
  ],
  "execution_time_ms": 342.5
}
```

### Ingest Data

```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "index_name": "my-products",
    "records": [
      {"name": "Widget A", "price": 29.99, "category": "Electronics"},
      {"name": "Widget B", "price": 49.99, "category": "Home"}
    ],
    "generate_schema": true
  }'
```

### View Agent Analytics (ES|QL Powered)

```bash
curl "http://localhost:8000/analytics?window=24h"
```

### Get Evidence Trace

```bash
curl "http://localhost:8000/evidence/trace-uuid-here"
```

### Trigger Self-Improvement

```bash
curl -X POST http://localhost:8000/self-improve
```

### List Agents & Workflows

```bash
curl http://localhost:8000/agents
curl http://localhost:8000/workflows
```

---

## ES|QL Examples

The system uses ES|QL extensively for analytics and self-improvement:

### Agent Performance Dashboard
```sql
FROM agent-performance-metrics
| WHERE timestamp > NOW() - 24h
| STATS
    total = COUNT(*),
    success_rate = AVG(CASE(success == true, 1.0, 0.0)) * 100,
    avg_latency = AVG(metrics.latency_ms)
  BY agent
| SORT success_rate DESC
```

### Evidence Trace Analysis
```sql
FROM agent-evidence-traces
| WHERE trace_id == "abc-123"
| SORT step_number ASC
| KEEP step_number, agent, action, reasoning, timestamp
```

### Detect Performance Degradation
```sql
FROM agent-performance-metrics
| WHERE timestamp > NOW() - 7d
| EVAL day = DATE_TRUNC(1 day, timestamp)
| STATS daily_success = AVG(CASE(success == true, 1.0, 0.0)) BY agent, day
| SORT agent, day
```

---

## Project Structure

```
es-agent-builder/
├── agent_builder/              # Core multi-agent package
│   ├── __init__.py
│   ├── config.py               # Central configuration & ES|QL templates
│   ├── orchestrator.py         # Multi-agent coordination engine
│   ├── agent_definitions.py    # Kibana Agent Builder registration configs
│   ├── agents/                 # Agent implementations
│   │   ├── planner_agent.py    # Intent classification & plan creation
│   │   ├── search_agent.py     # NL → ES DSL/ES|QL translation
│   │   ├── indexing_agent.py   # Schema detection & bulk indexing
│   │   └── reviewer_agent.py   # Self-improvement & guardrails
│   ├── tools/                  # Elasticsearch tool integrations
│   │   ├── esql_tools.py       # ES|QL query builder & executor
│   │   ├── search_tools.py     # Search DSL builder & executor
│   │   └── workflow_tools.py   # Elastic Workflow engine
│   ├── workflows/              # Declarative Elastic Workflow YAMLs
│   │   ├── data_ingestion.yaml
│   │   ├── search_optimization.yaml
│   │   └── self_improvement.yaml
│   └── evidence/               # Evidence trace system
│       └── tracker.py          # Records & retrieves audit traces
├── gateway/                    # FastAPI REST API
│   └── main.py                 # HTTP endpoints for agent pipeline
├── data/                       # Sample datasets
│   ├── labelled_data/          # Products & hospital data
│   └── unlabelled_data/        # Raw data for ingestion demos
├── frontend/                   # Web UI (Flask + Jinja2)
├── docker-compose.yml          # Full stack: ES + Kibana + Gateway
├── Dockerfile                  # Gateway container
├── requirements.txt            # Python dependencies
├── .env.example                # Environment template
├── ARCHITECTURE.md             # Detailed architecture docs
├── DEVPOST.md                  # Hackathon submission description
└── DEMO_SCRIPT.md              # 3-minute demo guide
```

---

## Hackathon Highlights

### Technical Execution (30%)
- **Full Agent Builder integration** with ES|QL, Search, and Workflow tools
- **4 specialized agents** coordinated by an orchestrator
- **3 Elastic Workflows** (YAML) for data ingestion, search optimization, self-improvement
- **Evidence trace system** logging every decision to Elasticsearch

### Potential Impact & Wow Factor (30%)
- **Self-improving agents**: The Reviewer Agent uses ES|QL to analyze all agents' behavior and auto-generates guardrail policies
- **Zero-code search**: Non-technical users describe what they need in natural language
- **Full explainability**: Every agent action is traceable with reasoning

### Demo (30%)
- Live query processing with real-time evidence traces
- Data ingestion with auto-schema detection
- Self-improvement cycle showing guardrail generation
- ES|QL analytics dashboard

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Agent Framework | Elastic Agent Builder (Kibana) |
| Query Language | ES\|QL (primary analytics) |
| Search Engine | Elasticsearch 8.x |
| Automation | Elastic Workflows (YAML) |
| Gateway API | FastAPI (Python 3.11) |
| Frontend | Flask + Jinja2 |
| Containerization | Docker Compose |
| Original Framework | AWS Strands SDK (search-agent) |

---

## License

Apache License 2.0 — see [LICENSE](LICENSE) for details.

---

## Team

Built by **Amit Kumar** for the [Elasticsearch Agent Builder Hackathon](https://elasticsearch.devpost.com/).
