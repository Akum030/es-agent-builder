# Architecture — Elastic Agent Builder Multi-Agent System

## Overview

Tensile Search implements a **multi-agent architecture** where four specialized AI agents coordinate through an orchestrator to handle search, indexing, and analytics tasks. The system is built on **Elastic Agent Builder** and uses **ES|QL** as the primary analytics and monitoring tool.

## System Architecture Diagram

```
                              ┌─────────────────────┐
                              │     User / Client    │
                              └──────────┬──────────┘
                                         │ HTTP
                                         ▼
                         ┌───────────────────────────────┐
                         │        Gateway API             │
                         │     (FastAPI — Port 8000)      │
                         │                               │
                         │  POST /query    GET /analytics │
                         │  POST /ingest   GET /evidence  │
                         │  POST /self-improve            │
                         └───────────────┬───────────────┘
                                         │
                                         ▼
                    ┌────────────────────────────────────────┐
                    │          Multi-Agent Orchestrator       │
                    │                                        │
                    │  • Routes requests to appropriate agent │
                    │  • Manages agent lifecycle              │
                    │  • Enforces guardrail policies          │
                    │  • Records evidence traces              │
                    └───────────────┬────────────────────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │                     │                     │
              ▼                     ▼                     ▼
   ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
   │  Planner Agent   │  │  Search Agent    │  │  Indexing Agent  │
   │                  │  │                  │  │                  │
   │  Intent →  Plan  │  │  NL → ES DSL    │  │  Data → Index   │
   │                  │  │  NL → ES|QL     │  │  Schema → Map   │
   │  Tools:          │  │                  │  │                  │
   │  • ES|QL         │  │  Tools:          │  │  Tools:          │
   │  • Search        │  │  • ES|QL         │  │  • ES|QL         │
   └────────┬─────────┘  │  • Search        │  │  • Search        │
            │             └────────┬─────────┘  │  • Workflow      │
            │                      │             └────────┬─────────┘
            └──────────┬───────────┘                      │
                       │                                  │
                       ▼                                  │
              ┌──────────────────┐                        │
              │  Reviewer Agent  │◀───────────────────────┘
              │                  │
              │  • Verify results│
              │  • ES|QL analytics│
              │  • Self-improve  │
              │  • Guardrails    │
              │                  │
              │  Tools:          │
              │  • ES|QL         │
              │  • Search        │
              │  • Workflow      │
              └────────┬─────────┘
                       │
                       ▼
         ┌──────────────────────────────────┐
         │        Elasticsearch 8.x         │
         │                                  │
         │  Data Indices:                   │
         │  • tensile-products              │
         │  • tensile-hospitals             │
         │                                  │
         │  Agent System Indices:            │
         │  • agent-actions-log             │
         │  • agent-evidence-traces         │
         │  • agent-performance-metrics     │
         │  • agent-guardrails-policies     │
         │  • agent-execution-plans         │
         └──────────────────────────────────┘
```

## Agent Pipeline Flow

### Request Processing (Plan → Retrieve → Reason → Act → Verify → Explain)

```
1. PLAN     │ Planner Agent classifies intent, discovers schemas,
            │ and creates a step-by-step execution plan.
            │
2. RETRIEVE │ Search Agent builds ES DSL / ES|QL queries based on
            │ the plan and retrieves results from Elasticsearch.
            │     — OR —
            │ Indexing Agent analyzes data, generates mappings,
            │ and bulk-indexes documents.
            │
3. REASON   │ Agents explain their query construction and
            │ decision-making in evidence traces.
            │
4. ACT      │ Execute the planned actions against Elasticsearch
            │ (search, index, aggregate, analyze).
            │
5. VERIFY   │ Reviewer Agent checks result quality using ES|QL,
            │ verifies correctness, and scores relevance.
            │
6. EXPLAIN  │ Complete evidence trace is compiled with reasoning
            │ for every step, stored in ES for auditability.
```

## Self-Improvement Cycle

The **Reviewer Agent** implements a continuous self-improvement loop:

```
┌─────────────────────────────────────────────────────┐
│                                                     │
│    ┌──────────┐     ┌──────────┐     ┌──────────┐  │
│    │ Analyze  │────▶│ Detect   │────▶│ Generate │  │
│    │ Metrics  │     │ Anomalies│     │ Policies │  │
│    │ (ES|QL)  │     │ (ES|QL)  │     │          │  │
│    └──────────┘     └──────────┘     └────┬─────┘  │
│         ▲                                  │        │
│         │                                  ▼        │
│    ┌──────────┐                      ┌──────────┐  │
│    │ Monitor  │◀─────────────────────│  Apply   │  │
│    │ Impact   │                      │  Fixes   │  │
│    └──────────┘                      └──────────┘  │
│                                                     │
└─────────────────────────────────────────────────────┘
         Self-Improvement Cycle (every 6 hours)
```

**ES|QL queries used in self-improvement:**

1. **Cross-agent performance**: Aggregates success rates, latencies, and health scores per agent
2. **Anomaly detection**: Identifies hourly degradation trends using `DATE_TRUNC`
3. **Evidence quality**: Measures reasoning coverage across traces
4. **Policy generation**: Creates guardrail rules for agents below the health threshold

## Elastic Workflows

Three declarative YAML workflows automate multi-step operations:

### 1. Data Ingestion Pipeline
```
Schema Analysis → Index Creation → Bulk Ingest → Quality Validation → Evidence Trace
```

### 2. Search Optimization Pipeline
```
Performance Analysis (ES|QL) → Degradation Detection → Pattern Analysis → Recommendations
```

### 3. Self-Improvement Cycle
```
Agent Metrics (ES|QL) → Anomaly Detection → Trace Quality → Policy Review →
Auto-Generate Guardrails → Evidence Recording → Summary Report
```

## Elasticsearch Index Design

### Data Indices

| Index | Purpose | Key Fields |
|-------|---------|------------|
| `tensile-products` | Product catalog | name, description, price, category |
| `tensile-hospitals` | Hospital directory | name, location, rating, specialties |

### Agent System Indices

| Index | Purpose | Key Fields |
|-------|---------|------------|
| `agent-actions-log` | Every agent action | agent, action_type, parameters, result, timestamp |
| `agent-evidence-traces` | Step-by-step reasoning | trace_id, step_number, agent, reasoning |
| `agent-performance-metrics` | Performance analytics | agent, action, success, metrics.latency_ms |
| `agent-guardrails-policies` | Safety rules | agent, policy_type, rules, active |
| `agent-execution-plans` | Planner outputs | intent, steps, assigned_agents |

## Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Agent Framework | Elastic Agent Builder | Agent definitions, tools, LLM integration |
| Query Analytics | ES\|QL | Piped analytics, self-monitoring, evidence analysis |
| Search Engine | Elasticsearch 8.x | Data storage, full-text search, aggregations |
| Automation | Elastic Workflows (YAML) | Declarative multi-step pipelines |
| Gateway | FastAPI (Python 3.11) | REST API for external consumers |
| Frontend | Flask + Jinja2 | Web interface |
| Container | Docker Compose | Local development stack |
