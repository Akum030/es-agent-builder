# Demo Script — 3-Minute Video Guide

## Pre-Demo Setup

```bash
# Start the stack
docker compose up -d

# Wait for all services to be healthy
docker compose ps  # All should show "healthy"

# Verify the gateway
curl http://localhost:8000/health
```

## Demo Flow (3 minutes)

### 0:00–0:15 — Title & Problem Statement

**Show**: Title slide or README hero section

> "Modern search infrastructure requires weeks of manual configuration — writing Elasticsearch mappings, tuning queries, managing data quality. Tensile Search solves this with self-improving AI agents built on Elastic Agent Builder."

---

### 0:15–0:45 — Architecture Overview (30s)

**Show**: Architecture diagram from ARCHITECTURE.md

> "Four specialized agents coordinate through an orchestrator:
> - Planner Agent classifies what you need
> - Search Agent builds optimized ES|QL queries
> - Indexing Agent handles data with auto-schema detection
> - Reviewer Agent — our secret weapon — monitors everything and generates guardrail policies automatically."

---

### 0:45–1:15 — Live Demo: Natural Language Search (30s)

**Show**: Terminal running curl commands

```bash
# Natural language search
curl -s -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Find electronics under $50 with good ratings", "trace": true}' \
  | python -m json.tool
```

> "Watch the evidence trace — the Planner classified this as a search request, discovered the products index, the Search Agent built an ES|QL query with price filtering, and the Reviewer verified result quality. Every step is logged."

**Highlight**: The `evidence_trace` array in the response showing step-by-step reasoning.

---

### 1:15–1:45 — Live Demo: Data Ingestion (30s)

**Show**: Terminal

```bash
# Ingest new data with auto-schema detection
curl -s -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "index_name": "demo-products",
    "records": [
      {"name": "Smart Watch", "price": 199, "category": "Wearables", "rating": 4.5},
      {"name": "Bluetooth Speaker", "price": 79, "category": "Audio", "rating": 4.2},
      {"name": "USB-C Hub", "price": 45, "category": "Accessories", "rating": 4.8}
    ],
    "generate_schema": true
  }' | python -m json.tool
```

> "The Indexing Agent analyzed the data, auto-generated a mapping with edge-ngram analyzers for autocomplete, bulk-indexed the documents, then ran ES|QL quality validation — all in one request."

---

### 1:45–2:15 — Self-Improvement Cycle (30s)

**Show**: Terminal

```bash
# Trigger self-improvement
curl -s -X POST http://localhost:8000/self-improve | python -m json.tool
```

> "This is the wow factor. The Reviewer Agent just ran ES|QL analytics across all agents — it aggregated performance metrics, detected anomaly patterns, and auto-generated guardrail policies for any agent below the health threshold. No human intervention."

```bash
# View analytics
curl -s "http://localhost:8000/analytics?window=1h" | python -m json.tool
```

> "ES|QL powers the entire self-monitoring system — from per-agent health scores to degradation detection."

---

### 2:15–2:45 — Elastic Workflows & Evidence Traces (30s)

**Show**: Terminal + YAML files

```bash
# Show available workflows
curl -s http://localhost:8000/workflows | python -m json.tool

# Show evidence trace
curl -s "http://localhost:8000/evidence/<trace-id>" | python -m json.tool
```

> "Three Elastic Workflows handle complex multi-step operations declaratively in YAML — data ingestion pipelines, search optimization, and the self-improvement cycle. Every agent action is recorded as an evidence trace with full reasoning — complete explainability."

---

### 2:45–3:00 — Wrap-Up (15s)

**Show**: List of agents

```bash
curl -s http://localhost:8000/agents | python -m json.tool
```

> "Tensile Search: a self-improving, multi-agent search infrastructure where agents coordinate, learn from their own analytics, and explain every decision. Built entirely on Elastic Agent Builder, ES|QL, and Elastic Workflows."

---

## Backup Commands (if something fails)

```bash
# Check if services are running
docker compose ps

# View gateway logs
docker compose logs -f gateway

# Restart gateway
docker compose restart gateway

# Health check
curl http://localhost:8000/health
```

## Key Points to Emphasize

1. **Self-improving**: Agents analyze their OWN performance and fix themselves
2. **ES|QL everywhere**: 11+ query templates for analytics, not just search
3. **Evidence traces**: Full auditability — every decision is explainable
4. **Elastic Workflows**: Declarative YAML automations, not imperative code
5. **Zero-code**: Natural language in, structured results out
