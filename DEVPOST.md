# Tensile Search — Devpost Submission

## Inspiration

Modern enterprises spend weeks configuring search infrastructure — writing Elasticsearch mappings, tuning queries, managing index lifecycle. Every new dataset means more manual DSL writing. We asked: **What if AI agents could handle the entire search lifecycle autonomously, and get better at it over time?**

## What it does

Tensile Search is a **self-improving multi-agent search infrastructure** built on Elastic Agent Builder. Four specialized agents — Planner, Search, Indexing, and Reviewer — coordinate to handle any data task through natural language:

- **"Find affordable hospitals near Delhi"** → The Planner classifies intent, the Search Agent builds optimized ES|QL queries, and the Reviewer verifies result quality.
- **"Index this product catalog"** → The Indexing Agent auto-detects schemas, generates optimized mappings with edge_ngram analyzers, bulk-indexes documents, and validates quality.
- **"How are my agents performing?"** → ES|QL analytics aggregating performance across all agents, detecting degradation trends, scoring health.

The **killer feature**: the Reviewer Agent runs a **self-improvement cycle** using ES|QL — analyzing its own team's behavior, detecting anomalies, and auto-generating guardrail policies. No human intervention needed.

## How we built it

- **Elastic Agent Builder**: Each agent is defined with specific ES|QL, Search, and Workflow tools
- **ES|QL**: The backbone — 11+ query templates for analytics, performance monitoring, evidence traces, and anomaly detection
- **Elastic Workflows**: 3 declarative YAML workflows for data ingestion, search optimization, and self-improvement
- **Evidence Traces**: Every agent action is logged to Elasticsearch with full reasoning chains
- **FastAPI Gateway**: REST API exposing the multi-agent pipeline to any consumer
- **Docker Compose**: Full development stack (Elasticsearch 8.x + Kibana + Gateway)

## Challenges we ran into

Designing agent coordination without creating bottlenecks. The key insight was making the Planner Agent thin (classify → discover → delegate) and the Reviewer Agent thick (verify → analyze → improve). ES|QL's piped syntax made complex analytics surprisingly elegant — particularly for the self-improvement cycle where we chain STATs, EVALs, and date-bucketing.

## Accomplishments that we're proud of

- **Self-improving agents**: The system genuinely gets better over time by analyzing its own performance data
- **Full evidence chains**: Every decision is traceable through Elasticsearch — search "why did the agent choose this index?" and get the reasoning
- **Zero-code search**: Non-technical users describe what they need; agents handle everything
- **ES|QL mastery**: 11 specialized query templates covering analytics, monitoring, anomaly detection, and guardrail enforcement

## What we learned

ES|QL is remarkably powerful for agent self-monitoring — the piped syntax maps perfectly to the "observe → analyze → act" pattern. Elastic Workflows' declarative YAML format was ideal for encoding multi-step agent procedures that can be versioned, reviewed, and improved over time.

## What's next for Tensile Search

- **A2A (Agent-to-Agent) protocol**: Direct agent communication for cross-system orchestration
- **MCP integration**: Expose agents as MCP tools for IDE and chat integration
- **Real-time streaming**: Ingest and search streaming data with live evidence traces
- **Visual workflow editor**: Build and modify Elastic Workflows through a drag-and-drop UI

## Built With

Elastic Agent Builder, ES|QL, Elasticsearch 8.x, Elastic Workflows, Python, FastAPI, Docker
